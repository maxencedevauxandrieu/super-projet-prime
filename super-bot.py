import argparse
import sys
import time

from selenium import webdriver
from selenium.webdriver.common.by import By
from selenium.webdriver.support.ui import WebDriverWait
from selenium.webdriver.support import expected_conditions as EC
from selenium.common.exceptions import (
    TimeoutException,
    NoSuchElementException,
    WebDriverException,
)


def create_driver(headless: bool = False) -> webdriver.Chrome:
    options = webdriver.ChromeOptions()
    if headless:
        options.add_argument("--headless=new")
    options.add_argument("--start-maximized")
    options.add_argument("--disable-gpu")
    options.add_argument("--no-sandbox")
    options.add_argument("--disable-dev-shm-usage")
    driver = webdriver.Chrome(options=options)
    return driver


def wait_and_type(driver: webdriver.Chrome, by: By, selector: str, text: str, timeout: int = 10) -> None:
    element = WebDriverWait(driver, timeout).until(
        EC.presence_of_element_located((by, selector))
    )
    element.clear()
    element.send_keys(text)


def try_click_hcaptcha_checkbox(driver: webdriver.Chrome, timeout: int = 15) -> bool:
    """Tente de cliquer la case du hCaptcha dans son iframe. Retourne True si succès."""
    try:
        # Attendre l'iframe du widget (plusieurs sélecteurs possibles selon le mode de rendu)
        iframe_selectors = [
            "#hcaptcha-container iframe",
            ".h-captcha iframe",
            "iframe[src*='hcaptcha.com']",
        ]

        iframe = None
        deadline = time.time() + timeout
        while time.time() < deadline and iframe is None:
            for sel in iframe_selectors:
                try:
                    iframe = WebDriverWait(driver, 2).until(
                        EC.presence_of_element_located((By.CSS_SELECTOR, sel))
                    )
                    break
                except TimeoutException:
                    continue
            if iframe is None:
                time.sleep(0.25)

        if iframe is None:
            return False

        driver.switch_to.frame(iframe)

        # Plusieurs sélecteurs possibles selon versions du widget
        possible_selectors = [
            'div[role="checkbox"]',
            'div.checkbox',
            'div.mark',
        ]
        checkbox = None
        for sel in possible_selectors:
            try:
                checkbox = WebDriverWait(driver, 3).until(
                    EC.element_to_be_clickable((By.CSS_SELECTOR, sel))
                )
                break
            except TimeoutException:
                continue

        if not checkbox:
            return False

        try:
            checkbox.click()
        except WebDriverException:
            # Repli: click via JS si un overlay empêche le click standard
            driver.execute_script("arguments[0].click();", checkbox)

        # Laisser le temps au callback de s'exécuter côté page
        time.sleep(1.0)
        return True
    except TimeoutException:
        return False
    finally:
        try:
            driver.switch_to.default_content()
        except WebDriverException:
            pass


def force_captcha_success_via_callback(driver: webdriver.Chrome) -> None:
    """Repli: appelle la fonction globale onCaptchaSuccess exposée par la page."""
    driver.execute_script(
        "if (window.onCaptchaSuccess) { window.onCaptchaSuccess('test-token'); }"
    )


def main() -> int:
    parser = argparse.ArgumentParser(description="Bot de connexion pour main.html")
    parser.add_argument("--url", default="http://127.0.0.1:5500/main.html", help="URL de la page de connexion")
    parser.add_argument("--email", default="maxence.devaux@gmail.com", help="Email à saisir")
    parser.add_argument("--password", default="MaxenceDevaux", help="Mot de passe à saisir")
    parser.add_argument("--headless", action="store_true", help="Lancer le navigateur en mode headless")
    args = parser.parse_args()

    driver = None
    try:
        driver = create_driver(headless=args.headless)
        driver.get(args.url)

        # Champs email / mot de passe
        wait_and_type(driver, By.ID, "email", args.email, 300)
        wait_and_type(driver, By.ID, "password", args.password, 300)

        # hCaptcha: tenter le clic sur la case
        clicked = try_click_hcaptcha_checkbox(driver)
        if not clicked:
            # Repli: forcer le succès via le callback global exposé par la page
            force_captcha_success_via_callback(driver)

        # Bouton "Se connecter"
        submit_btn = WebDriverWait(driver, 10).until(
            EC.element_to_be_clickable((By.ID, "submit-btn"))
        )
        submit_btn.click()

        # Attendre message de succès ou redirection
        try:
            WebDriverWait(driver, 10).until(
                EC.text_to_be_present_in_element((By.ID, "message"), "Connexion réussie !")
            )
        except TimeoutException:
            # Repli: attendre une éventuelle redirection
            WebDriverWait(driver, 10).until(EC.url_changes(args.url))

        print("OK: tentative de connexion effectuée.")
        return 0
    except (TimeoutException, NoSuchElementException, WebDriverException) as exc:
        print(f"ERREUR: {exc}")
        return 1
    finally:
        if driver is not None:
            # En mode normal on laisse quelques secondes pour visualiser, en headless on ferme immédiatement
            try:
                if not args.headless:
                    time.sleep(2)
            finally:
                driver.quit()


if __name__ == "__main__":
    sys.exit(main())


