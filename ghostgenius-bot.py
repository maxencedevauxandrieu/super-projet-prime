import os
import re
import time
import imaplib
import email
from email.utils import parsedate_to_datetime

from selenium import webdriver
from selenium.webdriver.common.by import By
from selenium.webdriver.support.ui import WebDriverWait
from selenium.webdriver.support import expected_conditions as EC
from selenium.webdriver.common.keys import Keys


driver = webdriver.Chrome()

# Ouvrir la page d'inscription
driver.get("https://www.ghostgenius.fr/sign-up")

# Attendre le champ e-mail, le remplir, puis soumettre avec ENTER
email_input = WebDriverWait(driver, 15).until(
    EC.visibility_of_element_located((By.CSS_SELECTOR, "input[name='email']"))
)
email_input.clear()
email_input.send_keys("hello@jorisdelorme.fr")
email_input.send_keys(Keys.ENTER)
# Capturer le timestamp de soumission pour filtrer les emails ultérieurs uniquement
submission_epoch = time.time()

# Ne pas fermer le navigateur ici: on attendra le code OTP et la validation

def _decode_message_part(msg_part) -> str:
    try:
        charset = msg_part.get_content_charset() or "utf-8"
        return msg_part.get_payload(decode=True).decode(charset, errors="ignore")
    except Exception:
        try:
            return msg_part.get_payload(decode=True).decode("utf-8", errors="ignore")
        except Exception:
            return ""


def fetch_six_digit_code_from_gmail(
    imap_user: str,
    imap_password: str,
    from_filter: str = "team@ghostgenius.fr",
    timeout_seconds: int = 120,
    poll_interval_seconds: int = 3,
    not_before_epoch: float | None = None,
) -> str | None:
    """Récupère le dernier code 6 chiffres envoyé par l'expéditeur spécifié (IMAP Gmail)."""
    end_time = time.time() + timeout_seconds
    while time.time() < end_time:
        try:
            mail = imaplib.IMAP4_SSL("imap.gmail.com")
            mail.login(imap_user, imap_password)
            mail.select("INBOX")

            # Rechercher les messages récents de l'expéditeur
            status, data = mail.search(None, 'FROM', f'"{from_filter}"')
            if status == "OK":
                ids = data[0].split()
                ids = ids[-10:]  # limiter aux 10 plus récents
                for msg_id in reversed(ids):  # parcourir du plus récent au plus ancien
                    status, msg_data = mail.fetch(msg_id, "(RFC822)")
                    if status != "OK":
                        continue
                    raw_email = msg_data[0][1]
                    message = email.message_from_bytes(raw_email)

                    # Filtrer les emails antérieurs à la soumission
                    if not_before_epoch is not None:
                        try:
                            date_hdr = message.get("Date")
                            if date_hdr:
                                dt = parsedate_to_datetime(date_hdr)
                                if dt.tzinfo is None:
                                    # supposer UTC si non précisé
                                    email_epoch = dt.timestamp()
                                else:
                                    email_epoch = dt.timestamp()
                                # légère marge de 2s pour décalages éventuels
                                if email_epoch + 0.0 < (not_before_epoch - 2.0):
                                    continue
                        except Exception:
                            # Si impossible de parser, on ne filtre pas
                            pass

                    # Chercher dans le sujet
                    subject = message.get("Subject", "") or ""
                    m = re.search(r"\b(\d{6})\b", subject)
                    if m:
                        mail.logout()
                        return m.group(1)

                    # Chercher dans le corps (texte et HTML)
                    parts_text: list[str] = []
                    if message.is_multipart():
                        for part in message.walk():
                            content_type = part.get_content_type()
                            if content_type in ("text/plain", "text/html"):
                                parts_text.append(_decode_message_part(part))
                    else:
                        parts_text.append(_decode_message_part(message))

                    body = "\n".join(parts_text)
                    m = re.search(r"\b(\d{6})\b", body)
                    if m:
                        mail.logout()
                        return m.group(1)

            mail.logout()
        except Exception:
            # On attend et on réessaie tant que le délai n'est pas dépassé
            pass

        time.sleep(poll_interval_seconds)

    return None


# Lecture des identifiants Gmail depuis les variables d'environnement
GMAIL_USER = os.environ.get("GMAIL_USER", "joris.delorme38@gmail.com")
GMAIL_PASSWORD = "ddzq gadj mhkh ntoy"

if GMAIL_PASSWORD:
    code = fetch_six_digit_code_from_gmail(
        GMAIL_USER,
        GMAIL_PASSWORD,
        from_filter="team@ghostgenius.fr",
        timeout_seconds=120,
        poll_interval_seconds=3,
        not_before_epoch=submission_epoch,
    )
    if code:
        print(f"CODE: {code}")
        # Saisir le code dans l'input OTP et valider
        try:
            otp_selectors = [
                "input[name='pin']",
                "input[autocomplete='one-time-code']",
                "input[data-input-otp='true']",
                "input[inputmode='numeric'][maxlength='6']",
            ]
            otp_input = None
            for css in otp_selectors:
                try:
                    otp_input = WebDriverWait(driver, 60).until(
                        EC.visibility_of_element_located((By.CSS_SELECTOR, css))
                    )
                    if otp_input:
                        break
                except Exception:
                    pass

            if not otp_input:
                # Dernier essai via XPath par id ou name
                try:
                    otp_input = WebDriverWait(driver, 15).until(
                        EC.visibility_of_element_located((By.XPATH, "//input[@name='pin' or @autocomplete='one-time-code' or @data-input-otp='true']"))
                    )
                except Exception:
                    otp_input = None

            if otp_input:
                try:
                    otp_input.clear()
                except Exception:
                    pass
                otp_input.send_keys(code)
                otp_input.send_keys(Keys.ENTER)
                # Attendre 15 secondes après validation
                time.sleep(15)
            else:
                print("Champ OTP introuvable sur la page.")
        finally:
            driver.quit()
    else:
        print("CODE: introuvable dans le délai imparti")
        driver.quit()
else:
    print("GMAIL_APP_PASSWORD (ou GMAIL_PASSWORD) non défini – impossible de lire la boîte mail.")
    driver.quit()

