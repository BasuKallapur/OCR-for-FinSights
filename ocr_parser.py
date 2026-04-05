import pdfplumber
import json
import re
from datetime import datetime

def parse_union_bank_statement(pdf_path):
    """
    Parse Union Bank statement PDF and extract transaction data
    """
    transactions = []
    
    try:
        with pdfplumber.open(pdf_path) as pdf:
            print(f"Processing PDF with {len(pdf.pages)} pages...")
            
            for page_num, page in enumerate(pdf.pages, 1):
                print(f"\n--- Processing Page {page_num} ---")
                
                # Extract tables from the page
                tables = page.extract_tables()
                
                if not tables:
                    print(f"No tables found on page {page_num}")
                    continue
                
                for table_num, table in enumerate(tables):
                    print(f"\nTable {table_num + 1} on page {page_num}:")
                    
                    for row_num, row in enumerate(table):
                        # Skip empty rows
                        if not row or all(cell is None or str(cell).strip() == '' for cell in row):
                            continue
                        
                        # Print raw row for debugging
                        print(f"Raw row {row_num}: {row}")
                        
                        # Skip header rows (look for common header keywords)
                        row_text = ' '.join([str(cell) for cell in row if cell])
                        if any(header in row_text.upper() for header in ['DATE', 'DESCRIPTION', 'DEBIT', 'CREDIT', 'BALANCE', 'PARTICULARS']):
                            print(f"Skipping header row: {row}")
                            continue
                        
                        # Try to parse transaction row
                        parsed_transaction = parse_transaction_row(row)
                        if parsed_transaction:
                            transactions.append(parsed_transaction)
                            print(f"✓ Parsed transaction: {parsed_transaction}")
    
    except Exception as e:
        print(f"Error processing PDF: {e}")
    
    return transactions

def parse_transaction_row(row):
    """
    Parse a single transaction row and extract fields
    """
    try:
        # Clean the row - remove None values and strip whitespace
        cleaned_row = [str(cell).strip() if cell is not None else '' for cell in row]
        
        # Skip if row doesn't have enough columns
        if len(cleaned_row) < 4:
            return None
        
        # Union Bank format appears to be:
        # [Serial, Date, Transaction_ID, Description, Amount, Balance]
        
        transaction = {}
        
        # Check if first column is a serial number (skip it)
        start_idx = 0
        if cleaned_row[0].isdigit():
            start_idx = 1
        
        # Extract date (usually second column after serial)
        if len(cleaned_row) > start_idx:
            date_str = cleaned_row[start_idx]
            transaction['date'] = parse_date(date_str)
        
        # Skip transaction ID, get description (usually 3rd column after serial)
        if len(cleaned_row) > start_idx + 2:
            transaction['description'] = cleaned_row[start_idx + 2]
        
        # Extract amount and balance (last two columns)
        if len(cleaned_row) >= 6:  # Format: Serial, Date, TxnID, Description, Amount, Balance
            amount_str = cleaned_row[-2]  # Second last column
            balance_str = cleaned_row[-1]  # Last column
            
            # Parse amount - handle (Dr) and (Cr) format
            amount = parse_union_bank_amount(amount_str)
            balance = parse_amount(balance_str)
            
            transaction['amount'] = amount
            transaction['debit'] = abs(amount) if amount < 0 else 0
            transaction['credit'] = amount if amount > 0 else 0
            transaction['balance'] = balance
        
        # Only return if we have valid date and amount
        if transaction.get('date') and transaction.get('amount') is not None:
            return transaction
        
    except Exception as e:
        print(f"Error parsing row {row}: {e}")
    
    return None

def parse_date(date_str):
    """
    Parse date string in various formats
    """
    if not date_str or date_str.strip() == '':
        return None
    
    # Common date formats in Indian bank statements
    date_formats = [
        '%d/%m/%Y',
        '%d-%m-%Y',
        '%d.%m.%Y',
        '%d/%m/%y',
        '%d-%m-%y',
        '%Y-%m-%d'
    ]
    
    for fmt in date_formats:
        try:
            return datetime.strptime(date_str.strip(), fmt).strftime('%Y-%m-%d')
        except ValueError:
            continue
    
    return None

def parse_union_bank_amount(amount_str):
    """
    Parse Union Bank specific amount format like '20.00 (Dr)' or '7664.50 (Cr)'
    """
    if not amount_str or amount_str.strip() == '':
        return 0.0
    
    # Remove extra whitespace
    amount_str = amount_str.strip()
    
    # Check if it's debit (Dr) or credit (Cr)
    is_debit = '(Dr)' in amount_str or '(dr)' in amount_str.lower()
    is_credit = '(Cr)' in amount_str or '(cr)' in amount_str.lower()
    
    # Extract the numeric part
    numeric_part = re.sub(r'[^\d.]', '', amount_str)
    
    try:
        amount = float(numeric_part)
        # Return negative for debits, positive for credits
        return -amount if is_debit else amount
    except ValueError:
        return 0.0

def parse_amount(amount_str):
    """
    Parse amount string and convert to float
    """
    if not amount_str or amount_str.strip() == '':
        return 0.0
    
    # Remove currency symbols and commas
    cleaned = re.sub(r'[₹,\s]', '', str(amount_str))
    
    # Handle negative amounts in parentheses
    if cleaned.startswith('(') and cleaned.endswith(')'):
        cleaned = '-' + cleaned[1:-1]
    
    try:
        return float(cleaned)
    except ValueError:
        return 0.0

def main():
    """
    Main function to process the statement
    """
    pdf_file = "basu_union_bank_statemetn.pdf"  # Using the exact filename you mentioned
    
    print("FinSight OCR Parser - Union Bank Statement")
    print("=" * 50)
    
    # Parse the statement
    transactions = parse_union_bank_statement(pdf_file)
    
    print(f"\n\nSUMMARY:")
    print(f"Total transactions extracted: {len(transactions)}")
    
    if transactions:
        print(f"\nFirst 5 transactions:")
        for i, txn in enumerate(transactions[:5], 1):
            print(f"{i}. {txn}")
        
        # Save to JSON file
        output_file = "extracted_transactions.json"
        with open(output_file, 'w') as f:
            json.dump(transactions, f, indent=2)
        
        print(f"\n✓ All transactions saved to {output_file}")
        
        # Print JSON structure for first transaction
        if transactions:
            print(f"\nSample JSON structure:")
            print(json.dumps(transactions[0], indent=2))
    
    else:
        print("No transactions found. Check the PDF format and parsing logic.")

if __name__ == "__main__":
    main()