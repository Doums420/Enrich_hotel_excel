import re

with open('hotel_enrichment_apollo.py', 'r') as f:
    content = f.read()

old_func = '''def validate_api_key(api_key: str) -> bool:
    """Validate that the Apollo API key works"""
    try:
        client = ApolloClient(api_key)
        # Try a simple search to validate
        response = client.search_organization("Marriott")
        return "error" not in response
    except:
        return False'''

new_func = '''def validate_api_key(api_key: str) -> bool:
    """Validate that the Apollo API key works"""
    try:
        import requests
        response = requests.get(
            'https://api.apollo.io/api/v1/organizations/enrich',
            params={'domain': 'marriott.com'},
            headers={
                'x-api-key': api_key,
                'Content-Type': 'application/json'
            }
        )
        return response.status_code == 200
    except:
        return False'''

content = content.replace(old_func, new_func)

with open('hotel_enrichment_apollo.py', 'w') as f:
    f.write(content)

print("Fixed!")
