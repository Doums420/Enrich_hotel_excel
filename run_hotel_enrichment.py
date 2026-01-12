#!/usr/bin/env python3
"""
Hotel Enrichment Runner
=======================
Main script to run the hotel enrichment pipeline.

Usage:
    python run_hotel_enrichment.py input.xlsx output.xlsx --api-key YOUR_API_KEY
    
Or with environment variable:
    export APOLLO_API_KEY=your_key_here
    python run_hotel_enrichment.py input.xlsx output.xlsx
"""

import os
import sys
import argparse
import pandas as pd
from datetime import datetime
from openpyxl import load_workbook
from openpyxl.styles import Font, PatternFill, Alignment, Border, Side

from hotel_enrichment_apollo import (
    HotelEnrichmentEngine,
    HotelResult,
    Contact,
    TARGET_ROLES,
    validate_api_key,
    get_api_key_from_env,
    generate_fallback_email
)


# ============================================================================
# EXCEL I/O
# ============================================================================

def read_input_excel(filepath: str) -> pd.DataFrame:
    """Read hotel data from Excel file"""
    print(f"📂 Reading input file: {filepath}")
    
    df = pd.read_excel(filepath)
    
    # Check for required columns
    required_cols = ['Hotel Name', 'Hotel Location']
    
    # Try alternative column names
    col_mapping = {
        'hotel name': 'Hotel Name',
        'name': 'Hotel Name',
        'hotel': 'Hotel Name',
        'hotel location': 'Hotel Location',
        'location': 'Hotel Location',
        'city': 'Hotel Location',
        'hotel type': 'Hotel Type',
        'type': 'Hotel Type',
        'category': 'Hotel Type'
    }
    
    # Normalize column names
    df.columns = [col_mapping.get(col.lower().strip(), col) for col in df.columns]
    
    # Check required columns exist
    missing = [col for col in required_cols if col not in df.columns]
    if missing:
        print(f"❌ Error: Missing required columns: {missing}")
        print(f"   Found columns: {list(df.columns)}")
        sys.exit(1)
    
    # Add Hotel Type if missing
    if 'Hotel Type' not in df.columns:
        df['Hotel Type'] = ''
    
    print(f"✓ Found {len(df)} hotels to process")
    return df


def write_output_excel(results: list, output_path: str):
    """Write enriched results to Excel with formatting"""
    print(f"\n📝 Writing output file: {output_path}")
    
    # Prepare data for DataFrame
    rows = []
    
    for result in results:
        row = {
            'Hotel Name': result.hotel_name,
            'Hotel Type': result.hotel_type,
            'Hotel Location': result.location,
            'Domain': result.domain,
            'Status': result.status
        }
        
        # Add target columns
        for i, contact in enumerate(result.targets, 1):
            prefix = f'T{i}'
            row[f'Target {i}'] = f'Target {i}'
            row[f'{prefix} Title'] = contact.title
            row[f'{prefix} First Name'] = contact.first_name
            row[f'{prefix} Last Name'] = contact.last_name
            row[f'{prefix} Role'] = contact.role
            row[f'{prefix} Email'] = contact.email
            row[f'{prefix} Email Confidence'] = contact.email_confidence
            row[f'{prefix} Phone'] = contact.phone
            row[f'{prefix} LinkedIn'] = contact.linkedin_url
        
        rows.append(row)
    
    # Create DataFrame
    df = pd.DataFrame(rows)
    
    # Define column order
    columns = [
        'Hotel Name', 'Hotel Type', 'Hotel Location', 'Domain', 'Status',
        'Target 1', 'T1 Title', 'T1 First Name', 'T1 Last Name', 'T1 Role', 
        'T1 Email', 'T1 Email Confidence', 'T1 Phone', 'T1 LinkedIn',
        'Target 2', 'T2 Title', 'T2 First Name', 'T2 Last Name', 'T2 Role',
        'T2 Email', 'T2 Email Confidence', 'T2 Phone', 'T2 LinkedIn',
        'Target 3', 'T3 Title', 'T3 First Name', 'T3 Last Name', 'T3 Role',
        'T3 Email', 'T3 Email Confidence', 'T3 Phone', 'T3 LinkedIn',
        'Target 4', 'T4 Title', 'T4 First Name', 'T4 Last Name', 'T4 Role',
        'T4 Email', 'T4 Email Confidence', 'T4 Phone', 'T4 LinkedIn',
    ]
    
    # Ensure all columns exist
    for col in columns:
        if col not in df.columns:
            df[col] = ''
    
    df = df[columns]
    
    # Write to Excel
    df.to_excel(output_path, index=False, sheet_name='Enriched Hotels')
    
    # Apply formatting
    apply_excel_formatting(output_path, len(results))
    
    print(f"✓ Output saved to: {output_path}")


def apply_excel_formatting(filepath: str, num_rows: int):
    """Apply professional formatting to the output Excel"""
    wb = load_workbook(filepath)
    ws = wb.active
    
    # Styles
    header_fill = PatternFill(start_color="1F4E79", end_color="1F4E79", fill_type="solid")
    header_font = Font(bold=True, color="FFFFFF", size=10)
    
    target1_fill = PatternFill(start_color="E2EFDA", end_color="E2EFDA", fill_type="solid")
    target2_fill = PatternFill(start_color="DDEBF7", end_color="DDEBF7", fill_type="solid")
    target3_fill = PatternFill(start_color="FCE4D6", end_color="FCE4D6", fill_type="solid")
    target4_fill = PatternFill(start_color="FFF2CC", end_color="FFF2CC", fill_type="solid")
    
    success_fill = PatternFill(start_color="C6EFCE", end_color="C6EFCE", fill_type="solid")
    partial_fill = PatternFill(start_color="FFEB9C", end_color="FFEB9C", fill_type="solid")
    failed_fill = PatternFill(start_color="FFC7CE", end_color="FFC7CE", fill_type="solid")
    
    thin_border = Border(
        left=Side(style='thin', color='CCCCCC'),
        right=Side(style='thin', color='CCCCCC'),
        top=Side(style='thin', color='CCCCCC'),
        bottom=Side(style='thin', color='CCCCCC')
    )
    
    # Format header row
    for cell in ws[1]:
        cell.fill = header_fill
        cell.font = header_font
        cell.alignment = Alignment(horizontal='center', vertical='center', wrap_text=True)
        cell.border = thin_border
    
    # Column widths
    col_widths = {
        'A': 35, 'B': 12, 'C': 20, 'D': 25, 'E': 10,  # Hotel info
        'F': 8, 'G': 6, 'H': 12, 'I': 12, 'J': 25, 'K': 30, 'L': 12, 'M': 12, 'N': 30,  # T1
        'O': 8, 'P': 6, 'Q': 12, 'R': 12, 'S': 25, 'T': 30, 'U': 12, 'V': 12, 'W': 30,  # T2
        'X': 8, 'Y': 6, 'Z': 12, 'AA': 12, 'AB': 25, 'AC': 30, 'AD': 12, 'AE': 12, 'AF': 30,  # T3
        'AG': 8, 'AH': 6, 'AI': 12, 'AJ': 12, 'AK': 25, 'AL': 30, 'AM': 12, 'AN': 12, 'AO': 30,  # T4
    }
    
    for col, width in col_widths.items():
        ws.column_dimensions[col].width = width
    
    # Format data rows
    for row in range(2, num_rows + 2):
        # Status column coloring
        status_cell = ws.cell(row=row, column=5)
        status = str(status_cell.value).lower()
        if status == 'success':
            status_cell.fill = success_fill
        elif status == 'partial':
            status_cell.fill = partial_fill
        elif status == 'failed':
            status_cell.fill = failed_fill
        
        # Target section coloring
        for col in range(6, 15):  # Target 1
            ws.cell(row=row, column=col).fill = target1_fill
        for col in range(15, 24):  # Target 2
            ws.cell(row=row, column=col).fill = target2_fill
        for col in range(24, 33):  # Target 3
            ws.cell(row=row, column=col).fill = target3_fill
        for col in range(33, 42):  # Target 4
            ws.cell(row=row, column=col).fill = target4_fill
        
        # Apply borders and alignment to all cells
        for col in range(1, 42):
            cell = ws.cell(row=row, column=col)
            cell.border = thin_border
            cell.alignment = Alignment(vertical='center')
    
    # Set row heights
    ws.row_dimensions[1].height = 35
    for row in range(2, num_rows + 2):
        ws.row_dimensions[row].height = 22
    
    # Freeze panes
    ws.freeze_panes = 'A2'
    
    wb.save(filepath)


# ============================================================================
# PROGRESS DISPLAY
# ============================================================================

def print_progress(current: int, total: int, hotel_name: str):
    """Print progress indicator"""
    pct = (current / total) * 100
    bar_length = 30
    filled = int(bar_length * current / total)
    bar = '█' * filled + '░' * (bar_length - filled)
    
    # Truncate hotel name if too long
    display_name = hotel_name[:40] + '...' if len(hotel_name) > 40 else hotel_name
    
    print(f"\r[{bar}] {pct:5.1f}% ({current}/{total}) - {display_name:<45}", end='', flush=True)


def print_summary(results: list):
    """Print enrichment summary"""
    total = len(results)
    success = sum(1 for r in results if r.status == 'success')
    partial = sum(1 for r in results if r.status == 'partial')
    failed = sum(1 for r in results if r.status == 'failed')
    
    # Count contacts
    named_contacts = 0
    fallback_emails = 0
    verified_emails = 0
    
    for result in results:
        for contact in result.targets:
            if contact.first_name:
                named_contacts += 1
            if contact.email and not contact.first_name:
                fallback_emails += 1
            if contact.email_confidence == 'verified':
                verified_emails += 1
    
    print("\n")
    print("=" * 60)
    print("ENRICHMENT SUMMARY")
    print("=" * 60)
    print(f"\n📊 Hotels Processed: {total}")
    print(f"   ✓ Success (4/4 contacts): {success}")
    print(f"   ◐ Partial (1-3 contacts): {partial}")
    print(f"   ✗ Failed (0 contacts):    {failed}")
    print(f"\n📧 Contacts Found:")
    print(f"   Named contacts:     {named_contacts}")
    print(f"   Verified emails:    {verified_emails}")
    print(f"   Fallback emails:    {fallback_emails}")
    print(f"   Total emails:       {named_contacts + fallback_emails}")
    print("=" * 60)


# ============================================================================
# MAIN
# ============================================================================

def main():
    parser = argparse.ArgumentParser(
        description='Enrich hotel data with decision-maker contacts using Apollo API',
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
Examples:
  python run_hotel_enrichment.py hotels.xlsx output.xlsx --api-key YOUR_KEY
  
  # Or using environment variable:
  export APOLLO_API_KEY=your_key_here
  python run_hotel_enrichment.py hotels.xlsx output.xlsx
  
Input file should have columns:
  - Hotel Name (required)
  - Hotel Location (required)  
  - Hotel Type (optional)
        """
    )
    
    parser.add_argument('input_file', help='Input Excel file with hotel data')
    parser.add_argument('output_file', help='Output Excel file for enriched data')
    parser.add_argument('--api-key', '-k', help='Apollo API key (or set APOLLO_API_KEY env var)')
    parser.add_argument('--test', '-t', action='store_true', help='Test mode: process only first 5 hotels')
    
    args = parser.parse_args()
    
    # Get API key
    api_key = args.api_key or get_api_key_from_env()
    
    if not api_key:
        print("❌ Error: Apollo API key required")
        print("   Provide via --api-key argument or APOLLO_API_KEY environment variable")
        print("\n   Get your API key from: https://app.apollo.io/settings/integrations/api_keys")
        sys.exit(1)
    
    # Validate API key
    print("🔑 Validating Apollo API key...")
    if not validate_api_key(api_key):
        print("❌ Error: Invalid Apollo API key")
        sys.exit(1)
    print("✓ API key validated")
    
    # Check input file exists
    if not os.path.exists(args.input_file):
        print(f"❌ Error: Input file not found: {args.input_file}")
        sys.exit(1)
    
    # Read input
    df = read_input_excel(args.input_file)
    
    # Test mode - limit to first 5
    if args.test:
        print("⚠️  Test mode: Processing only first 5 hotels")
        df = df.head(5)
    
    # Convert to list of dicts
    hotels = [
        {
            'hotel_name': row['Hotel Name'],
            'hotel_type': row.get('Hotel Type', ''),
            'location': row['Hotel Location']
        }
        for _, row in df.iterrows()
    ]
    
    # Initialize engine
    print(f"\n🚀 Starting enrichment of {len(hotels)} hotels...")
    print("-" * 60)
    
    engine = HotelEnrichmentEngine(api_key)
    
    # Process hotels
    start_time = datetime.now()
    results = engine.enrich_batch(hotels, progress_callback=print_progress)
    elapsed = datetime.now() - start_time
    
    print()  # New line after progress bar
    
    # Write output
    write_output_excel(results, args.output_file)
    
    # Print summary
    print_summary(results)
    print(f"\n⏱️  Total time: {elapsed}")
    print(f"📁 Output file: {args.output_file}")


if __name__ == "__main__":
    main()
