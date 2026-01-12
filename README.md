# Hotel Decision-Maker Enrichment Pipeline

## Quick Start (Mac)

### Step 1: Install Dependencies
Open Terminal and run:
```bash
pip3 install -r requirements.txt
```

### Step 2: Get Your Apollo API Key
1. Go to [app.apollo.io](https://app.apollo.io)
2. Click on **Settings** (gear icon)
3. Go to **Integrations** → **API Keys**
4. Click **Create New Key**
5. Copy the key (starts with something like `xxxxxxxx-xxxx-xxxx...`)

### Step 3: Run the Pipeline
```bash
cd /path/to/apollo_hotel_enrichment
python3 run_hotel_enrichment.py input.xlsx output.xlsx --api-key YOUR_API_KEY
```

---

## Detailed Installation Guide

### For Mac Users

1. **Ensure Python is installed** (you already have Python 3.14):
   ```bash
   python3 --version
   ```

2. **Navigate to the folder** where you downloaded the files:
   ```bash
   cd ~/Downloads/apollo_hotel_enrichment
   ```

3. **Install required packages**:
   ```bash
   pip3 install -r requirements.txt
   ```
   
   If that doesn't work, try:
   ```bash
   python3 -m pip install -r requirements.txt
   ```

4. **Verify installation**:
   ```bash
   python3 -c "import pandas; import openpyxl; import requests; print('All packages installed!')"
   ```

### For Windows Users

1. Open **Command Prompt** or **PowerShell**

2. Navigate to the folder:
   ```bash
   cd C:\Users\YourName\Downloads\apollo_hotel_enrichment
   ```

3. Install packages:
   ```bash
   pip install -r requirements.txt
   ```

---

## Input File Format

Your input Excel file needs these columns:

| Hotel Name | Hotel Location | Hotel Type |
|------------|----------------|------------|
| The Ritz London | London, UK | Luxury |
| Marriott Times Square | New York, USA | Business |
| Four Seasons Sydney | Sydney, Australia | Luxury |

**Required columns:**
- `Hotel Name` - Full name of the hotel
- `Hotel Location` - City and/or country

**Optional columns:**
- `Hotel Type` - Category (Luxury, Business, Resort, etc.)

---

## Usage

### Basic Usage
```bash
python3 run_hotel_enrichment.py input.xlsx output.xlsx --api-key YOUR_API_KEY
```

### Using Environment Variable (Recommended)
Set your API key once so you don't have to type it every time:

**Mac/Linux:**
```bash
export APOLLO_API_KEY=your_api_key_here
python3 run_hotel_enrichment.py input.xlsx output.xlsx
```

**Windows (Command Prompt):**
```bash
set APOLLO_API_KEY=your_api_key_here
python run_hotel_enrichment.py input.xlsx output.xlsx
```

**Windows (PowerShell):**
```bash
$env:APOLLO_API_KEY="your_api_key_here"
python run_hotel_enrichment.py input.xlsx output.xlsx
```

### Test Mode (First 5 Hotels Only)
To test with a small batch first:
```bash
python3 run_hotel_enrichment.py input.xlsx output.xlsx --api-key YOUR_KEY --test
```

---

## Output File

The enriched Excel file contains:

| Column | Description |
|--------|-------------|
| Hotel Name | Original hotel name |
| Hotel Type | Original hotel type |
| Hotel Location | Original location |
| Domain | Detected email domain |
| Status | success / partial / failed |
| **Target 1** | General Manager / Hotel Manager |
| T1 Title | Mr / Ms |
| T1 First Name | Contact's first name |
| T1 Last Name | Contact's last name |
| T1 Role | Exact job title |
| T1 Email | Email address |
| T1 Email Confidence | verified / likely / department_fallback |
| T1 Phone | Phone number (if available) |
| T1 LinkedIn | LinkedIn profile URL |
| **Target 2** | Director of Operations |
| **Target 3** | Director of IT |
| **Target 4** | Director of Rooms |

---

## Target Role Priorities

### Target 1 - General Management
- General Manager
- Hotel Manager
- Managing Director
- Area General Manager

### Target 2 - Operations
- Director of Operations
- Operations Manager
- Chief Operating Officer

### Target 3 - Technology
- Director of IT
- IT Director
- Head of Engineering
- Technology Manager

### Target 4 - Rooms Division
- Director of Rooms
- Rooms Division Manager
- Guest Relations Manager
- Front Office Manager

---

## Troubleshooting

### "ModuleNotFoundError: No module named 'pandas'"
```bash
pip3 install pandas openpyxl requests
```

### "Permission denied"
```bash
pip3 install --user -r requirements.txt
```

### "API key invalid"
- Check you copied the full key from Apollo
- Ensure there are no extra spaces
- Verify your Apollo subscription is active

### "Rate limit exceeded"
- The script automatically waits and retries
- If persistent, wait a few minutes before running again

### "No contacts found"
- Some hotels have limited data in Apollo
- Independent/boutique hotels may have less coverage
- Try adding more location details

---

## API Usage & Costs

### Apollo API Calls Per Hotel
- 1 organization search (to find domain)
- 4 people searches (one per target)
- **Total: ~5 API calls per hotel**

### Estimating Credits Needed
| Hotels | API Calls | Recommended Plan |
|--------|-----------|------------------|
| 100 | ~500 | Professional |
| 500 | ~2,500 | Professional |
| 1,000 | ~5,000 | Organization |
| 2,000+ | ~10,000+ | Organization+ |

---

## Files Included

| File | Description |
|------|-------------|
| `run_hotel_enrichment.py` | Main script - run this |
| `hotel_enrichment_apollo.py` | Core library with Apollo API |
| `requirements.txt` | Python dependencies |
| `README.md` | This documentation |
| `sample_input.xlsx` | Example input file |

---

## Example Session

```bash
# Navigate to folder
cd ~/Downloads/apollo_hotel_enrichment

# Set API key
export APOLLO_API_KEY=abc123...

# Run enrichment
python3 run_hotel_enrichment.py my_hotels.xlsx enriched_hotels.xlsx

# Output:
# 🔑 Validating Apollo API key...
# ✓ API key validated
# 📂 Reading input file: my_hotels.xlsx
# ✓ Found 100 hotels to process
# 
# 🚀 Starting enrichment of 100 hotels...
# ------------------------------------------------------------
# [██████████████████████████████] 100.0% (100/100) - The Ritz London
# 
# 📝 Writing output file: enriched_hotels.xlsx
# ✓ Output saved to: enriched_hotels.xlsx
# 
# ============================================================
# ENRICHMENT SUMMARY
# ============================================================
# 
# 📊 Hotels Processed: 100
#    ✓ Success (4/4 contacts): 45
#    ◐ Partial (1-3 contacts): 48
#    ✗ Failed (0 contacts):    7
# 
# 📧 Contacts Found:
#    Named contacts:     285
#    Verified emails:    142
#    Fallback emails:    115
#    Total emails:       400
# ============================================================
```

---

## Support

If you run into issues:
1. Check the troubleshooting section above
2. Ensure all files are in the same folder
3. Verify your Apollo API key is valid and has credits

For Apollo-specific issues:
- Apollo Documentation: https://apolloio.github.io/apollo-api-docs/
- Apollo Support: support@apollo.io
