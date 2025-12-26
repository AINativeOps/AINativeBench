#!/usr/bin/env python
"""Test script to process all emails in the inbox.
Gets the total count of emails and processes each one individually by calling main.py.
"""

import os
import sys
import subprocess
import argparse
from datetime import datetime
from pathlib import Path


def get_total_email_count(time_filter: str = "in:inbox", mock_mode: bool = False) -> int:
    """Get the total count of emails in the inbox.
    
    Args:
        time_filter: Gmail search query (default: "in:inbox")
        mock_mode: If True, count test case files instead of Gmail emails
    
    Returns:
        Total count of emails (excluding self-sent emails)
    """
    # In mock mode, count test case files
    if mock_mode:
        test_cases_dir = Path("test_cases")
        if not test_cases_dir.exists():
            print("❌ test_cases directory not found")
            return 0
        
        # Match files with pattern 001.json to 999.json (covers 001-100 range)
        test_files = list(test_cases_dir.glob("[0-9][0-9][0-9].json"))
        total_count = len(test_files)
        print(f"🎭 Mock Mode: Found {total_count} test case files")
        return total_count
    
    try:
        # Try to use Gmail API
        from langchain_community.agent_toolkits import GmailToolkit
        from langchain_community.tools.gmail.search import GmailSearch
        
        print(f"🔍 Searching for emails with filter: {time_filter}")
        
        gmail_toolkit = GmailToolkit()
        search_tool = GmailSearch(api_resource=gmail_toolkit.api_resource)
        # Use max_results to fetch more emails (default is only 10)
        emails = search_tool.invoke({
            "query": time_filter,
            "max_results": 100  # Increase from default 10 to 100
        })
        
        if not emails:
            print("📭 No emails found.")
            return 0
        
        # Filter out emails sent by the user
        my_email = os.environ.get("MY_EMAIL", "").lower()
        filtered_emails = []
        
        for email in emails:
            sender = email.get("sender", "").lower()
            if not my_email or my_email not in sender:
                filtered_emails.append(email)
        
        total_count = len(filtered_emails)
        print(f"📊 Total emails found: {len(emails)}")
        print(f"📊 Emails from others: {total_count}")
        
        return total_count
        
    except Exception as e:
        print(f"⚠️ Gmail API unavailable: {str(e)}")
        print("📌 Using demo mode with 3 sample emails")
        return 3  # Demo mode has 3 emails


def process_all_emails(time_filter: str = "in:inbox", mock_mode: bool = False):
    """Process all emails by calling main.py for each email index.
    
    Args:
        time_filter: Gmail search query (default: "in:inbox")
        mock_mode: If True, run in mock mode using test_cases
    """
    print("="*60)
    print("📧 Email Auto Responder - Batch Processing")
    if mock_mode:
        print("🎭 Running in MOCK MODE")
    print("="*60)
    print(f"⏰ Started at: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")
    print()
    
    # Get total email count
    total_emails = get_total_email_count(time_filter, mock_mode)
    
    if total_emails == 0:
        print("✅ No emails to process.")
        return
    
    print()
    print(f"🚀 Starting to process {total_emails} emails...")
    print()
    
    # Process each email
    success_count = 0
    failed_count = 0
    
    for email_index in range(total_emails):
        print("-"*60)
        print(f"📬 Processing email {email_index + 1}/{total_emails} (index: {email_index})")
        print("-"*60)
        
        try:
            # Call main.py with the email index
            cmd = [
                sys.executable,
                "src/email_auto_responder_flow/main.py",
                "--email-index", str(email_index)
            ]
            
            # Add --mock flag if in mock mode
            if mock_mode:
                cmd.append("--mock")
            
            result = subprocess.run(
                cmd,
                capture_output=False,  # Show output in real-time
                text=True,
                check=True
            )
            
            print(f"✅ Email {email_index + 1} processed successfully")
            success_count += 1
            
        except subprocess.CalledProcessError as e:
            print(f"❌ Email {email_index + 1} failed with error code: {e.returncode}")
            failed_count += 1
        except Exception as e:
            print(f"❌ Email {email_index + 1} failed with error: {str(e)}")
            failed_count += 1
        
        print()
    
    # Summary
    print("="*60)
    print("📊 Batch Processing Summary")
    print("="*60)
    print(f"✅ Successfully processed: {success_count}/{total_emails}")
    print(f"❌ Failed: {failed_count}/{total_emails}")
    print(f"⏰ Completed at: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")
    print("="*60)


if __name__ == "__main__":
    # Load environment variables
    from dotenv import load_dotenv
    load_dotenv()
    
    # Parse command line arguments
    parser = argparse.ArgumentParser(description="Batch process emails")
    parser.add_argument(
        "--no-mock",
        action="store_true",
        help="Disable mock mode - use Gmail API instead of test_cases"
    )
    parser.add_argument(
        "--time-filter",
        type=str,
        default="in:inbox",
        help="Gmail search query (default: in:inbox)"
    )
    
    args = parser.parse_args()
    
    # Default to mock mode unless --no-mock is specified
    mock_mode = not args.no_mock
    
    # Process all emails with specified filter
    process_all_emails(time_filter=args.time_filter, mock_mode=mock_mode)
