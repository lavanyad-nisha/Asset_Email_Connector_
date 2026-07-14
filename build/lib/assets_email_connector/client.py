import imaplib
import email
from email.message import Message
from typing import List, Optional, Tuple, Dict, Any
import logging
import msal

logger = logging.getLogger(__name__)

class EnterpriseEmailConnector:
    """
    Enterprise-grade email connector for processing email assets securely.
    Supports secure IMAP connections over SSL.
    """

    def __init__(self, host: str, username: str, password: Optional[str] = None, port: int = 993,
                 tenant_id: Optional[str] = None, client_id: Optional[str] = None, client_secret: Optional[str] = None) -> None:
        """
        Initializes the EnterpriseEmailConnector.

        Args:
            host (str): The IMAP server host (e.g., 'imap.gmail.com', 'outlook.office365.com').
            username (str): The email account username.
            password (str, optional): The email account password.
            port (int, optional): The IMAP SSL port. Defaults to 993.
            tenant_id (str, optional): Azure Tenant ID for OAuth2.
            client_id (str, optional): Azure Client ID for OAuth2.
            client_secret (str, optional): Azure Client Secret for OAuth2.
        """
        self.host = host
        self.port = port
        self.username = username
        self.password = password
        self.tenant_id = tenant_id
        self.client_id = client_id
        self.client_secret = client_secret
        self.connection: Optional[imaplib.IMAP4_SSL] = None

    def connect(self) -> bool:
        """
        Establishes a secure connection to the IMAP server.

        Returns:
            bool: True if connection and login are successful, False otherwise.
        """
        try:
            self.connection = imaplib.IMAP4_SSL(self.host, self.port)
            
            if self.password:
                self.connection.login(self.username, self.password)
            elif self.tenant_id and self.client_id and self.client_secret:
                token = self._get_msal_token()
                if not token:
                    logger.error("Failed to acquire MSAL token.")
                    return False
                auth_string = self._generate_xoauth2_string(token)
                self.connection.authenticate('XOAUTH2', lambda x: auth_string)
            else:
                logger.error("Insufficient credentials provided for authentication.")
                return False
                
            logger.info(f"Successfully connected and logged in to {self.host}")
            return True
        except imaplib.IMAP4.error as e:
            logger.error(f"IMAP Authentication failed: {e}")
            return False
        except Exception as e:
            logger.error(f"An unexpected error occurred during connection: {e}")
            return False

    def _get_msal_token(self) -> Optional[str]:
        """Acquires an OAuth2 Access Token using MSAL."""
        try:
            authority = f"https://login.microsoftonline.com/{self.tenant_id}"
            app = msal.ConfidentialClientApplication(
                self.client_id, authority=authority, client_credential=self.client_secret
            )
            scopes = ["https://outlook.office365.com/.default"]
            result = app.acquire_token_for_client(scopes=scopes)
            
            if "access_token" in result:
                return result["access_token"]
            else:
                logger.error(f"MSAL Token Error: {result.get('error_description', result)}")
                return None
        except Exception as e:
            logger.error(f"Exception during MSAL token acquisition: {e}")
            return None

    def _generate_xoauth2_string(self, token: str) -> bytes:
        """Generates the bytes string required for IMAP XOAUTH2."""
        auth_string = f"user={self.username}\x01auth=Bearer {token}\x01\x01"
        return auth_string.encode("utf-8")

    def fetch_emails(self, mailbox: str = "inbox", search_criteria: str = "ALL") -> Dict[str, Any]:
        """
        Fetches emails from the specified mailbox based on search criteria.

        Args:
            mailbox (str, optional): The mailbox to select. Defaults to "inbox".
            search_criteria (str, optional): The IMAP search criteria. Defaults to "ALL".

        Returns:
            Dict[str, Any]: A dictionary containing total emails count and list of parsed email data.
        """
        emails_data: List[Dict[str, Any]] = []

        if not self.connection:
            logger.error("Connection is not established. Call connect() first.")
            return {"total_emails": len(emails_data), "emails": emails_data}

        try:
            status, messages = self.connection.select(mailbox, readonly=True)
            if status != "OK":
                logger.error(f"Failed to select mailbox {mailbox}: {messages}")
                return {"total_emails": len(emails_data), "emails": emails_data}

            status, search_data = self.connection.search(None, search_criteria)
            if status != "OK":
                logger.error(f"Failed to search emails with criteria '{search_criteria}': {search_data}")
                return {"total_emails": len(emails_data), "emails": emails_data}

            email_ids = search_data[0].split()

            for e_id in email_ids:
                try:
                    # Fetch RFC822 format of the email
                    status, msg_data = self.connection.fetch(e_id, "(RFC822)")
                    if status != "OK":
                        logger.error(f"Failed to fetch email ID {e_id}")
                        continue

                    for response_part in msg_data:
                        if isinstance(response_part, tuple):
                            raw_email = response_part[1]
                            parsed_email = self._parse_email(raw_email)
                            if parsed_email:
                                emails_data.append(parsed_email)

                except Exception as e:
                    logger.error(f"Error fetching or parsing email ID {e_id}: {e}")

        except Exception as e:
            logger.error(f"An error occurred during fetch_emails: {e}")

        return {
            "total_emails": len(emails_data),
            "emails": emails_data
        }

    def _parse_email(self, raw_email_bytes: bytes) -> Optional[Dict[str, Any]]:
        """
        Parses raw email bytes into a structured dictionary.
        Utilizes robust decoding with errors="ignore" to prevent runtime crashes.

        Args:
            raw_email_bytes (bytes): The raw email payload.

        Returns:
            Optional[Dict[str, Any]]: Parsed email data or None if parsing fails.
        """
        try:
            # Decode using standard unicode error isolation
            decoded_email = raw_email_bytes.decode("utf-8", errors="ignore")
            msg: Message = email.message_from_string(decoded_email)

            subject = msg.get("Subject", "")
            body = self._extract_body(msg)

            return {
                "subject": subject,
                "body": body,
            }
        except Exception as e:
            logger.error(f"Error parsing email payload: {e}")
            return None

    def _extract_body(self, msg: Message) -> str:
        """
        Extracts the body content from an email message.

        Args:
            msg (Message): The email message object.

        Returns:
            str: The extracted plain text body.
        """
        body = ""
        try:
            if msg.is_multipart():
                for part in msg.walk():
                    content_type = part.get_content_type()
                    content_disposition = str(part.get("Content-Disposition"))

                    if content_type == "text/plain" and "attachment" not in content_disposition:
                        payload = part.get_payload(decode=True)
                        if payload:
                            body += payload.decode("utf-8", errors="ignore")
            else:
                payload = msg.get_payload(decode=True)
                if payload:
                    body = payload.decode("utf-8", errors="ignore")
        except Exception as e:
            logger.error(f"Error extracting email body: {e}")
        
        return body

    def disconnect(self) -> None:
        """
        Closes the mailbox and terminates the IMAP connection safely.
        """
        if self.connection:
            try:
                self.connection.close()
                self.connection.logout()
                logger.info("Successfully disconnected from IMAP server.")
            except Exception as e:
                logger.error(f"Error during disconnect: {e}")
            finally:
                self.connection = None
