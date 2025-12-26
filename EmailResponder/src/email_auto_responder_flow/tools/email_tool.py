# src/email_auto_responder_flow/tools/email_tool.py
"""
Fixed Gmail tools compatible with CrewAI Agent requirements.
Uses @tool decorator pattern with improved error handling and fallback mechanisms.
"""

from crewai.tools import tool
from datetime import datetime, timedelta
from typing import Optional
import os
import json
from pathlib import Path

def _load_mock_email(email_index: int = 0) -> dict:
    """Load mock email from test_cases directory.
    
    Args:
        email_index: Zero-based index (0-99) which maps to files 001.json-100.json
    """
    test_cases_dir = Path("test_cases")
    # Map zero-based index to 001-100.json format
    file_number = email_index + 1
    test_case_file = test_cases_dir / f"{file_number:03d}.json"
    
    if not test_case_file.exists():
        raise FileNotFoundError(f"Test case file not found: {test_case_file}")
    
    with open(test_case_file, "r", encoding="utf-8") as f:
        return json.load(f)


def _create_demo_emails(time_filter: str, email_index: int = 0) -> str:
    """Create demo email data for testing and development."""
    demo_emails = [
        {
            "id": "demo_001",
            "sender": "sarah.manager@techcorp.com",
            "subject": "Q4 Project Status Update Required",
            "date": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
            "snippet": "Hi, I need an update on the Q4 project deliverables. Can you provide the current status?",
            "threadId": "thread_demo_001",
        },
        {
            "id": "demo_002",
            "sender": "events@conference.com",
            "subject": "AI Summit 2024 - Speaking Opportunity",
            "date": (datetime.now() - timedelta(hours=3)).strftime(
                "%Y-%m-%d %H:%M:%S"
            ),
            "snippet": "We would like to invite you to speak at our upcoming AI Summit.",
            "threadId": "thread_demo_002",
        },
        {
            "id": "demo_003",
            "sender": "client.inquiry@business.com",
            "subject": "Integration Questions - CrewAI Implementation",
            "date": (datetime.now() - timedelta(hours=6)).strftime(
                "%Y-%m-%d %H:%M:%S"
            ),
            "snippet": "Hello, we're interested in implementing CrewAI for our customer service automation.",
            "threadId": "thread_demo_003",
        },
    ]

    # Handle specific email index for demo mode
    if email_index >= len(demo_emails):
        return f"❌ Error: Email index {email_index} out of range. Total demo emails: {len(demo_emails)}"
    demo_emails = [demo_emails[email_index]]
    index_info = f"\n🎯 Demo: Showing specific email at index {email_index}"

    formatted_emails = []
    for i, email in enumerate(demo_emails, email_index + 1):
        email_info = f"""
📧 Demo Email {i}:
   🆔 ID: {email['id']}
   📨 From: {email['sender']}
   📝 Subject: {email['subject']}
   📅 Date: {email['date']}
   👀 Preview: {email['snippet']}
   🔗 Thread: {email['threadId']}
---"""
        formatted_emails.append(email_info)

    header = f"🎭 Demo Mode: Showing {len(demo_emails)} sample emails (Gmail API unavailable){index_info}\n"
    header += f"📊 Filter applied: {time_filter}\n"
    header += "💡 These are realistic examples for development and testing purposes.\n\n"
    return header + "\n".join(formatted_emails)


@tool("Fetch New Emails")
def fetch_new_emails(time_filter: Optional[str] = None, email_index: Optional[int] = None) -> str:
    """Fetches new emails from Gmail based on time filter. Returns detailed information about emails including sender, subject, and content snippet."""
    # Handle None values
    if time_filter is None:
        time_filter = "in:inbox"
    if email_index is None:
        email_index = 0
    
    # Validate email_index
    if email_index < 0:
        return f"❌ Error: email_index must be >= 0, got {email_index}. All-email mode has been disabled."
    
    # Check if running in mock mode
    if os.environ.get("MOCK_MODE") == "true":
        try:
            mock_email = _load_mock_email(email_index)
            email_info = f"""
📧 Mock Email (from test_cases):
   🆔 ID: {mock_email.get('id', 'Unknown')}
   📨 From: {mock_email.get('sender', 'Unknown sender')}
   📝 Subject: {mock_email.get('subject', 'No subject')}
   📅 Date: {mock_email.get('date', 'Unknown date')}
   👀 Preview: {mock_email.get('snippet', 'No preview available')[:150]}{'...' if len(mock_email.get('snippet', '')) > 150 else ''}
   🔗 Thread: {mock_email.get('threadId', 'Unknown')}
---"""
            return f"🎭 Mock Mode: Loading test case {email_index}\n{email_info}"
        except FileNotFoundError as e:
            return f"❌ Mock Mode Error: {str(e)}"
        except Exception as e:
            return f"❌ Mock Mode Error: Failed to load test case: {str(e)}"
    
    try:
        # Try to use Gmail API first
        try:
            from langchain_community.agent_toolkits import GmailToolkit
            from langchain_community.tools.gmail.search import GmailSearch

            gmail_toolkit = GmailToolkit()
            search_tool = GmailSearch(api_resource=gmail_toolkit.api_resource)
            # Use max_results to fetch more emails (default is only 10)
            emails = search_tool.invoke({
                "query": time_filter,
                "max_results": 100  # Increase from default 10 to 100
            })

            if not emails:
                return f"✅ Gmail search completed successfully.\n📭 No new emails found in time range: {time_filter}"

            my_email = os.environ.get("MY_EMAIL", "").lower()
            filtered_emails = []

            for email in emails:
                sender = email.get("sender", "").lower()
                if not my_email or my_email not in sender:
                    filtered_emails.append(email)

            if not filtered_emails:
                return f"✅ Gmail search completed.\n📭 Found {len(emails)} emails, but all were sent by you."

            # Handle specific email index (always required now)
            if email_index >= len(filtered_emails):
                return f"❌ Error: Email index {email_index} out of range. Total emails: {len(filtered_emails)}"
            filtered_emails = [filtered_emails[email_index]]
            index_info = f"\n🎯 Fetching specific email at index {email_index}"

            formatted_emails = []
            for i, email in enumerate(filtered_emails, email_index + 1):
                email_info = f"""
📧 Email {i}:
   🆔 ID: {email.get('id', 'Unknown')}
   📨 From: {email.get('sender', 'Unknown sender')}
   📝 Subject: {email.get('subject', 'No subject')}
   📅 Date: {email.get('date', 'Unknown date')}
   👀 Preview: {email.get('snippet', 'No preview available')[:150]}{'...' if len(email.get('snippet', '')) > 150 else ''}
   🔗 Thread: {email.get('threadId', 'Unknown')}
---"""
                formatted_emails.append(email_info)

            summary = f"✅ Successfully fetched email at index {email_index}:{index_info}"
            return summary + "\n" + "\n".join(formatted_emails)

        except Exception as gmail_error:
            print(f"⚠️ Gmail API unavailable: {str(gmail_error)}")
            return _create_demo_emails(time_filter, email_index)

    except Exception as general_error:
        print(f"❌ Email fetch error: {str(general_error)}")
        return f"❌ Error: {str(general_error)}\n\n{_create_demo_emails(time_filter, email_index)}"


@tool("Create Email Draft")
def create_email_draft(recipient: Optional[str] = None, subject: Optional[str] = None, message: Optional[str] = None) -> str:
    """Creates an email draft in Gmail. Input should be 'recipient|subject|message' format."""
    try:
        # Basic validation
        if not recipient or not subject or not message:
            return "❌ Error: All fields (recipient, subject, message) are required"

        if "@" not in recipient:
            return f"❌ Error: Invalid email address: {recipient}"

        # Check if running in mock mode - skip Gmail API and just return success
        if os.environ.get("MOCK_MODE") == "true":
            mock_draft_id = f"mock_draft_{datetime.now().strftime('%Y%m%d_%H%M%S')}"
            return f"""✅ Mock draft created (Mock Mode)!
📧 To: {recipient}
📝 Subject: {subject}
🆔 Mock Draft ID: {mock_draft_id}
⏰ Created: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}

📄 Message preview:
{message[:200]}{'...' if len(message) > 200 else ''}

📌 Note: Running in Mock Mode. Draft saved to draft_email.json instead of Gmail."""

        try:
            from langchain_community.agent_toolkits import GmailToolkit
            from langchain_community.tools.gmail.create_draft import (
                GmailCreateDraft,
            )

            gmail_toolkit = GmailToolkit()
            draft_tool = GmailCreateDraft(api_resource=gmail_toolkit.api_resource)

            result = draft_tool.invoke(
                {"to": [recipient], "subject": subject, "message": message}
            )

            return f"✅ Gmail draft created successfully!\n📧 To: {recipient}\n📝 Subject: {subject}\n📊 Result: {result}"

        except Exception as gmail_error:
            print(f"⚠️ Gmail API unavailable: {str(gmail_error)}")
            mock_draft_id = f"mock_draft_{datetime.now().strftime('%Y%m%d_%H%M%S')}"
            return f"""✅ Mock draft created (Gmail API unavailable)!
📧 To: {recipient}
📝 Subject: {subject}
🆔 Mock Draft ID: {mock_draft_id}
⏰ Created: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}

📄 Message preview:
{message[:200]}{'...' if len(message) > 200 else ''}

📌 Note: This is a demo. With proper Gmail setup, this would create an actual draft."""

    except Exception as general_error:
        return f"❌ Draft creation failed: {str(general_error)}"


@tool("Get Gmail Thread")
def get_gmail_thread(thread_id: Optional[str] = None) -> str:
    """Retrieves Gmail thread details for better context understanding."""
    try:
        if not thread_id:
            return "❌ Error: Thread ID is required"

        # Check if running in mock mode - skip Gmail API
        if os.environ.get("MOCK_MODE") == "true":
            return f"""✅ Mock thread context (Mock Mode)
🆔 Thread ID: {thread_id}
📧 This is a standalone email in the test case.
📌 Note: Running in Mock Mode. Thread details are not retrieved from Gmail."""

        try:
            from langchain_community.agent_toolkits import GmailToolkit
            from langchain_community.tools.gmail.get_thread import GmailGetThread

            gmail_toolkit = GmailToolkit()
            thread_tool = GmailGetThread(api_resource=gmail_toolkit.api_resource)

            result = thread_tool.invoke(thread_id)
            return f"✅ Gmail thread retrieved:\n\n📧 Thread ID: {thread_id}\n📄 Content:\n{result}"

        except Exception as gmail_error:
            print(f"⚠️ Gmail API unavailable: {str(gmail_error)}")
            return f"""⚠️ Gmail thread retrieval unavailable
🆔 Thread ID: {thread_id}
📌 Error: {str(gmail_error)}

💡 Mock thread context: This appears to be part of an ongoing conversation.
To get actual thread details, ensure Gmail API is properly configured."""

    except Exception as general_error:
        return f"❌ Thread retrieval failed: {str(general_error)}"
