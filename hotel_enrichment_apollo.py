#!/usr/bin/env python3
"""
Hotel Decision-Maker Enrichment Pipeline with Apollo API
=========================================================
Enriches hotel data with verified decision-maker contacts using Apollo's API.

Features:
- Apollo People Search API for finding contacts by company + job title
- Apollo People Enrichment for verified emails
- Automatic domain detection for hotel chains
- Rate limiting and error handling
- Progress tracking and resume capability
"""

import os
import re
import json
import time
import logging
import requests
from dataclasses import dataclass, field, asdict
from typing import Optional, List, Dict, Tuple
from urllib.parse import urlparse

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)


# ============================================================================
# CONFIGURATION
# ============================================================================

# Apollo API Configuration
APOLLO_BASE_URL = "https://api.apollo.io/v1"
APOLLO_RATE_LIMIT_DELAY = 1.0  # seconds between API calls

# Target Role Priorities
TARGET_ROLES = {
    1: {
        "titles": [
            "General Manager",
            "Hotel Manager", 
            "Managing Director",
            "Area General Manager",
            "Hotel Director",
            "GM"
        ],
        "department_email": "gm",
        "fallback_emails": ["gm", "generalmanager", "manager"]
    },
    2: {
        "titles": [
            "Director of Operations",
            "Operations Manager",
            "Operations Director",
            "Chief Operating Officer",
            "COO",
            "Hotel Operations Manager"
        ],
        "department_email": "operations",
        "fallback_emails": ["operations", "ops"]
    },
    3: {
        "titles": [
            "Director of IT",
            "IT Director",
            "Head of IT",
            "IT Manager",
            "Director of Technology",
            "Technology Manager",
            "Chief Technology Officer",
            "CTO",
            "Head of Engineering"
        ],
        "department_email": "it",
        "fallback_emails": ["it", "technology", "tech"]
    },
    4: {
        "titles": [
            "Director of Rooms",
            "Rooms Division Manager",
            "Director of Rooms Division",
            "Guest Relations Manager",
            "Director of Guest Relations",
            "Front Office Manager",
            "Director of Front Office"
        ],
        "department_email": "rooms",
        "fallback_emails": ["rooms", "guestrelations", "frontoffice", "reservations"]
    }
}

# Known hotel chain domains
HOTEL_CHAIN_DOMAINS = {
    'marriott': 'marriott.com',
    'hilton': 'hilton.com',
    'hyatt': 'hyatt.com',
    'ihg': 'ihg.com',
    'intercontinental': 'ihg.com',
    'holiday inn': 'ihg.com',
    'crowne plaza': 'ihg.com',
    'accor': 'accor.com',
    'sofitel': 'accor.com',
    'novotel': 'accor.com',
    'fairmont': 'accor.com',
    'raffles': 'raffles.com',
    'radisson': 'radissonhotels.com',
    'wyndham': 'wyndham.com',
    'best western': 'bestwestern.com',
    'four seasons': 'fourseasons.com',
    'ritz carlton': 'ritzcarlton.com',
    'ritz-carlton': 'ritzcarlton.com',
    'rosewood': 'rosewoodhotels.com',
    'mandarin oriental': 'mohg.com',
    'shangri-la': 'shangri-la.com',
    'shangri la': 'shangri-la.com',
    'peninsula': 'peninsula.com',
    'w hotel': 'marriott.com',
    'st regis': 'marriott.com',
    'st. regis': 'marriott.com',
    'westin': 'marriott.com',
    'sheraton': 'marriott.com',
    'le meridien': 'marriott.com',
    'le méridien': 'marriott.com',
    'jw marriott': 'marriott.com',
    'waldorf astoria': 'hilton.com',
    'conrad': 'hilton.com',
    'doubletree': 'hilton.com',
    'hampton': 'hilton.com',
    'embassy suites': 'hilton.com',
    'park hyatt': 'hyatt.com',
    'grand hyatt': 'hyatt.com',
    'andaz': 'hyatt.com',
    'mgm': 'mgmresorts.com',
    'caesars': 'caesars.com',
    'bellagio': 'bellagio.com',
    'venetian': 'venetian.com',
    'langham': 'langhamhotels.com',
    'oberoi': 'oberoihotels.com',
    'taj': 'tajhotels.com',
    'aman': 'aman.com',
    'como': 'comohotels.com',
    'six senses': 'sixsenses.com',
    'one&only': 'oneandonlyresorts.com',
    'one and only': 'oneandonlyresorts.com',
    'banyan tree': 'banyantree.com',
    'anantara': 'anantara.com',
    'kempinski': 'kempinski.com',
    'jumeirah': 'jumeirah.com',
    'dorchester': 'dorchestercollection.com',
    'corinthia': 'corinthia.com',
    'belmond': 'belmond.com',
    'oetker': 'oetkercollection.com',
    'rocco forte': 'roccofortehotels.com',
}


# ============================================================================
# DATA STRUCTURES
# ============================================================================

@dataclass
class Contact:
    """Represents a decision-maker contact"""
    title: str = ""              # Mr/Ms/Dr
    first_name: str = ""
    last_name: str = ""
    role: str = ""
    email: str = ""
    email_confidence: str = ""   # verified/likely/guessed
    phone: str = ""
    linkedin_url: str = ""
    source: str = ""             # apollo/web/fallback
    apollo_id: str = ""


@dataclass 
class HotelResult:
    """Enrichment result for a single hotel"""
    hotel_name: str
    hotel_type: str
    location: str
    domain: str = ""
    apollo_org_id: str = ""
    targets: List[Contact] = field(default_factory=lambda: [Contact() for _ in range(4)])
    status: str = "pending"      # pending/success/partial/failed
    error_message: str = ""


# ============================================================================
# APOLLO API CLIENT
# ============================================================================

class ApolloClient:
    """Apollo API client with rate limiting and error handling"""
    
    def __init__(self, api_key: str):
        self.api_key = api_key
        self.base_url = APOLLO_BASE_URL
        self.session = requests.Session()
        self.session.headers.update({
            "Content-Type": "application/json",
            "Cache-Control": "no-cache",
            "x-api-key": api_key
        })
        self.last_request_time = 0
        
    def _rate_limit(self):
        """Enforce rate limiting between requests"""
        elapsed = time.time() - self.last_request_time
        if elapsed < APOLLO_RATE_LIMIT_DELAY:
            time.sleep(APOLLO_RATE_LIMIT_DELAY - elapsed)
        self.last_request_time = time.time()
    
    def _make_request(self, method: str, endpoint: str, data: dict = None) -> dict:
        """Make an API request with error handling"""
        self._rate_limit()
        
        url = f"{self.base_url}/{endpoint}"
        
        try:
            if method.upper() == "GET":
                response = self.session.get(url, params=data)
            else:
                response = self.session.post(url, json=data)
            
            response.raise_for_status()
            return response.json()
            
        except requests.exceptions.HTTPError as e:
            if response.status_code == 429:
                logger.warning("Rate limit hit, waiting 60 seconds...")
                time.sleep(60)
                return self._make_request(method, endpoint, data)
            elif response.status_code == 401:
                raise Exception("Invalid Apollo API key")
            else:
                logger.error(f"API error: {e}")
                return {"error": str(e)}
                
        except Exception as e:
            logger.error(f"Request failed: {e}")
            return {"error": str(e)}
    
    def search_organization(self, name: str, domain: str = None) -> dict:
        """Search for an organization by name or domain"""
        params = {
            "q_organization_name": name,
            "per_page": 5
        }
        
        if domain:
            params["organization_domains[]"] = domain
            
        return self._make_request("POST", "mixed_companies/search", params=params)
    
    def enrich_organization(self, domain: str) -> dict:
        """Enrich organization data by domain"""
        data = {"domain": domain}
        return self._make_request("GET", "organizations/enrich", data)
    
    def search_people(self, 
                      organization_domains: List[str] = None,
                      organization_name: str = None,
                      titles: List[str] = None,
                      per_page: int = 10) -> dict:
        """
        Search for people at an organization with specific titles.
        This is the main API for finding decision-makers.
        """
        data = {
            "page": 1,
            "per_page": per_page
        }
        
        if organization_domains:
            data["q_organization_domains"] = "\n".join(organization_domains)
        
        if organization_name:
            data["q_organization_name"] = organization_name
            
        if titles:
            data["person_titles"] = titles
            
        return self._make_request("POST", "mixed_people/api_search", data)
    
    def enrich_person(self, 
                      email: str = None,
                      first_name: str = None,
                      last_name: str = None,
                      organization_name: str = None,
                      domain: str = None) -> dict:
        """Enrich person data - get verified email"""
        data = {}
        
        if email:
            data["email"] = email
        if first_name:
            data["first_name"] = first_name
        if last_name:
            data["last_name"] = last_name
        if organization_name:
            data["organization_name"] = organization_name
        if domain:
            data["domain"] = domain
            
        return self._make_request("POST", "people/match", data)
    
    def bulk_people_enrichment(self, details: List[dict]) -> dict:
        """Bulk enrich multiple people at once"""
        data = {"details": details}
        return self._make_request("POST", "people/bulk_match", data)


# ============================================================================
# DOMAIN UTILITIES
# ============================================================================

def normalize_domain(url: str) -> str:
    """Extract and normalize root domain from URL"""
    if not url:
        return ""
    
    if not url.startswith(('http://', 'https://')):
        url = 'https://' + url
    
    try:
        parsed = urlparse(url)
        domain = parsed.netloc.lower()
        
        if domain.startswith('www.'):
            domain = domain[4:]
        
        domain = domain.split(':')[0]
        return domain
    except:
        return ""


def get_chain_domain(hotel_name: str) -> Optional[str]:
    """Get domain for known hotel chains"""
    name_lower = hotel_name.lower()
    
    for chain, domain in HOTEL_CHAIN_DOMAINS.items():
        if chain in name_lower:
            return domain
    
    return None


def infer_title(first_name: str) -> str:
    """Infer Mr/Ms from common first names"""
    if not first_name:
        return ""
    
    male_names = {
        'james', 'john', 'robert', 'michael', 'william', 'david', 'richard',
        'joseph', 'thomas', 'charles', 'christopher', 'daniel', 'matthew',
        'anthony', 'mark', 'donald', 'steven', 'paul', 'andrew', 'joshua',
        'peter', 'george', 'edward', 'brian', 'ronald', 'timothy', 'jason',
        'jeffrey', 'ryan', 'jacob', 'gary', 'nicholas', 'eric', 'jonathan',
        'patrick', 'frank', 'scott', 'kevin', 'christian', 'benjamin',
        'samuel', 'gregory', 'alexander', 'raymond', 'jack', 'dennis',
        'olivier', 'philippe', 'jean', 'pierre', 'marco', 'stefan', 'hans',
        'mohammed', 'ahmed', 'ali', 'raj', 'kumar', 'thibaut', 'torsten',
        'joseph', 'simon', 'thomas', 'patrick', 'emmanuele', 'christian'
    }
    
    female_names = {
        'mary', 'patricia', 'jennifer', 'linda', 'elizabeth', 'barbara',
        'susan', 'jessica', 'sarah', 'karen', 'lisa', 'nancy', 'betty',
        'margaret', 'sandra', 'ashley', 'kimberly', 'emily', 'donna',
        'michelle', 'dorothy', 'carol', 'amanda', 'melissa', 'deborah',
        'stephanie', 'rebecca', 'sharon', 'laura', 'cynthia', 'kathleen',
        'amy', 'angela', 'anna', 'marie', 'sophie', 'claire', 'emma',
        'olivia', 'charlotte', 'tessa', 'kremi', 'rainy', 'amanda'
    }
    
    name_lower = first_name.lower().strip()
    
    if name_lower in male_names:
        return "Mr"
    elif name_lower in female_names:
        return "Ms"
    
    return ""


def generate_fallback_email(target_num: int, domain: str) -> str:
    """Generate department fallback email"""
    if not domain or target_num not in TARGET_ROLES:
        return ""
    
    dept = TARGET_ROLES[target_num]["department_email"]
    return f"{dept}@{domain}"


# ============================================================================
# MAIN ENRICHMENT ENGINE
# ============================================================================

class HotelEnrichmentEngine:
    """Main engine for enriching hotel data with Apollo API"""
    
    def __init__(self, api_key: str):
        self.apollo = ApolloClient(api_key)
        self.results_cache = {}
        
    def enrich_hotel(self, hotel_name: str, hotel_type: str, location: str) -> HotelResult:
        """
        Enrich a single hotel with decision-maker contacts.
        
        Args:
            hotel_name: Name of the hotel
            hotel_type: Type (Luxury, Business, etc.)
            location: City/Country location
            
        Returns:
            HotelResult with populated contacts
        """
        result = HotelResult(
            hotel_name=hotel_name,
            hotel_type=hotel_type,
            location=location
        )
        
        logger.info(f"Processing: {hotel_name} ({location})")
        
        # Step 1: Determine domain
        result.domain = self._find_domain(hotel_name, location)
        
        if not result.domain:
            logger.warning(f"  Could not determine domain for {hotel_name}")
            result.status = "failed"
            result.error_message = "Could not determine hotel domain"
            return result
        
        logger.info(f"  Domain: {result.domain}")
        
        # Step 2: Find contacts for each target
        contacts_found = 0
        
        for target_num in range(1, 5):
            logger.info(f"  Finding Target {target_num}...")
            
            contact = self._find_contact_for_target(
                hotel_name=hotel_name,
                domain=result.domain,
                target_num=target_num
            )
            
            result.targets[target_num - 1] = contact
            
            if contact.first_name:
                contacts_found += 1
                logger.info(f"    ✓ Found: {contact.first_name} {contact.last_name} - {contact.role}")
            elif contact.email:
                logger.info(f"    → Using fallback: {contact.email}")
            else:
                logger.info(f"    ✗ No contact found")
        
        # Set status
        if contacts_found == 4:
            result.status = "success"
        elif contacts_found > 0:
            result.status = "partial"
        else:
            result.status = "failed"
            
        return result
    
    def _find_domain(self, hotel_name: str, location: str) -> str:
        """Find the hotel's domain"""
        # First check known chains
        chain_domain = get_chain_domain(hotel_name)
        if chain_domain:
            return chain_domain
        
        # Try Apollo organization search
        try:
            response = self.apollo.search_organization(hotel_name)
            
            if "organizations" in response and response["organizations"]:
                org = response["organizations"][0]
                domain = org.get("primary_domain") or org.get("domain")
                if domain:
                    return normalize_domain(domain)
        except Exception as e:
            logger.warning(f"  Organization search failed: {e}")
        
        # Try to construct from hotel name
        # e.g., "The Grand Hotel" -> "thegrandhotel.com"
        simplified = re.sub(r'[^a-zA-Z0-9]', '', hotel_name.lower())
        return f"{simplified}.com"
    
    def _find_contact_for_target(self, hotel_name: str, domain: str, target_num: int) -> Contact:
        """Find a contact for a specific target role"""
        contact = Contact()
        target_config = TARGET_ROLES.get(target_num, {})
        titles = target_config.get("titles", [])
        
        if not titles:
            return contact
        
        # Set default role
        contact.role = titles[0]
        
        # Try Apollo People Search
        try:
            response = self.apollo.search_people(
                organization_domains=[domain],
                organization_name=hotel_name,
                titles=titles,
                per_page=5
            )
            
            if "people" in response and response["people"]:
                person = response["people"][0]
                
                contact.first_name = person.get("first_name", "")
                contact.last_name = person.get("last_name", "")
                contact.role = person.get("title", titles[0])
                contact.email = person.get("email", "")
                contact.phone = person.get("phone_number", "") or person.get("sanitized_phone", "")
                contact.linkedin_url = person.get("linkedin_url", "")
                contact.apollo_id = person.get("id", "")
                contact.title = infer_title(contact.first_name)
                contact.source = "apollo"
                
                # Check email confidence
                email_status = person.get("email_status", "")
                if email_status == "verified":
                    contact.email_confidence = "verified"
                elif contact.email:
                    contact.email_confidence = "likely"
                
                return contact
                
        except Exception as e:
            logger.warning(f"    People search failed: {e}")
        
        # Fallback: try person enrichment with common email patterns
        # (This uses the People Match endpoint)
        if not contact.email and domain:
            contact.email = generate_fallback_email(target_num, domain)
            contact.email_confidence = "department_fallback"
            contact.source = "fallback"
        
        return contact
    
    def enrich_batch(self, hotels: List[dict], progress_callback=None) -> List[HotelResult]:
        """
        Enrich a batch of hotels.
        
        Args:
            hotels: List of dicts with hotel_name, hotel_type, location
            progress_callback: Optional callback(current, total, hotel_name)
            
        Returns:
            List of HotelResult objects
        """
        results = []
        total = len(hotels)
        
        for i, hotel in enumerate(hotels):
            if progress_callback:
                progress_callback(i + 1, total, hotel.get("hotel_name", ""))
            
            result = self.enrich_hotel(
                hotel_name=hotel.get("hotel_name", ""),
                hotel_type=hotel.get("hotel_type", ""),
                location=hotel.get("location", "")
            )
            results.append(result)
            
        return results


# ============================================================================
# UTILITY FUNCTIONS
# ============================================================================

def validate_api_key(api_key: str) -> bool:
    """Validate that the Apollo API key works"""
    try:
        import requests
        response = requests.get(
            'https://api.apollo.io/api/v1/organizations/enrich',
            params={'domain': 'marriot.com'},
            headers={
                'x-api-key': api_key,
                'Content-Type': 'application/json'
                }
            )
        return response.status_code == 200
    except:
        return False


def get_api_key_from_env() -> Optional[str]:
    """Get Apollo API key from environment variable"""
    return os.environ.get("APOLLO_API_KEY")
