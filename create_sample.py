#!/usr/bin/env python3
"""Generate sample input file"""
import pandas as pd

data = {
    'Hotel Name': [
        'The Rosewood London',
        'Four Seasons Hotel George V Paris',
        'Mandarin Oriental Hyde Park London',
        'The Peninsula Hong Kong',
        'Raffles Hotel Singapore',
        'The Ritz Paris',
        'Claridges London',
        'The Savoy London',
        'Park Hyatt Tokyo',
        'Aman Tokyo'
    ],
    'Hotel Type': [
        'Luxury',
        'Luxury',
        'Luxury',
        'Luxury',
        'Luxury Heritage',
        'Luxury',
        'Luxury',
        'Luxury',
        'Luxury',
        'Luxury'
    ],
    'Hotel Location': [
        'London, UK',
        'Paris, France',
        'London, UK',
        'Hong Kong',
        'Singapore',
        'Paris, France',
        'London, UK',
        'London, UK',
        'Tokyo, Japan',
        'Tokyo, Japan'
    ]
}

df = pd.DataFrame(data)
df.to_excel('sample_input.xlsx', index=False)
print("Created sample_input.xlsx with 10 hotels")
