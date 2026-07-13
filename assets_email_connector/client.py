import imaplib
import email
from email.message import Message
from typing import List, Optional, Tuple, Dict, Any
import logging

logger = logging.getLogger(__name__)

class EnterpriseEmailConnector:
    """
    Enterprise-grade email connector for processing email assets securely.
    Supports secure IMAP connections over SSL.
    """

    def __init__(self, host: str, username: str, password: str, port: int = 993) -> None:
        """
        Initializes the EnterpriseEmailConnector.

        Args:
            host (str): The IMAP server host (e.g., 'imap.gmail.com', 'outlook.office365.com').
            username (str): The email account username.
            password (str): The email account password.
            port (int, optional): The IMAP SSL port. Defaults to 993.
        """
        self.host = host
        self.port = port
        self.username = username
        self.password = password
        self.connection: Optional[imaplib.IMAP4_SSL] = None

    def connect(self) -> bool:
        """
        Establishes a secure connection to the IMAP server.

        Returns:
            bool: True if connection and login are successful, False otherwise.
        """
        try:
            self.connection = imaplib.IMAP4_SSL(self.host, self.port)
            self.connection.login(self.username, self.password)
            logger.info(f"Successfully connected and logged in to {self.host}")
            return True
        except imaplib.IMAP4.error as e:
            logger.error(f"IMAP Authentication failed: {e}")
            return False
        except Exception as e:
            logger.error(f"An unexpected error occurred during connection: {e}")
            return False

    def fetch_emails(self, mailbox: str = "inbox", search_criteria: str = "ALL") -> List[Dict[str, Any]]:
        """
        Fetches emails from the specified mailbox based on search criteria.

        Args:
            mailbox (str, optional): The mailbox to select. Defaults to "inbox".
            search_criteria (str, optional): The IMAP search criteria. Defaults to "ALL".

        Returns:
            List[Dict[str, Any]]: A list of dictionaries containing parsed email data.
        """
        emails_data: List[Dict[str, Any]] = []

        if not self.connection:
            logger.error("Connection is not established. Call connect() first.")
            return emails_data

        try:
            status, messages = self.connection.select(mailbox, readonly=True)
            if status != "OK":
                logger.error(f"Failed to select mailbox {mailbox}: {messages}")
                return emails_data

            status, search_data = self.connection.search(None, search_criteria)
            if status != "OK":
                logger.error(f"Failed to search emails with criteria '{search_criteria}': {search_data}")
                return emails_data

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

        return emails_data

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
            sender = msg.get("From", "")
            body = self._extract_body(msg)

            return {
                "subject": subject,
                "sender": sender,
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
