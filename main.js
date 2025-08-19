(() => {
  const form = document.getElementById('login-form');
  const emailInput = document.getElementById('email');
  const passwordInput = document.getElementById('password');
  const messageEl = document.getElementById('message');
  const submitBtn = document.getElementById('submit-btn');

  let captchaToken = null;
  let hcaptchaWidgetId = null;
  let pendingLoginData = null;
  const HCAPTCHA_SIZE = 'normal';

  window.onCaptchaSuccess = (token) => {
    captchaToken = token;
    setMessage('Captcha validé.', '');
    // Poursuivre la connexion si une soumission était en attente
    if (pendingLoginData) {
      const data = pendingLoginData;
      pendingLoginData = null;
      continueLogin(data);
    } else {
      submitBtn.disabled = false;
    }
  };

  window.onCaptchaExpired = function() {
    captchaToken = null;
    setMessage('Le captcha a expiré. Merci de recommencer.', 'error');
    // Laisser le bouton actif pour permettre de relancer
  };

  // Rendu explicite du widget hCaptcha
  window.onHcaptchaLoad = function() {
    if (window.hcaptcha && document.getElementById('hcaptcha-container')) {
      try {
        hcaptchaWidgetId = window.hcaptcha.render('hcaptcha-container', {
          sitekey: '10000000-ffff-ffff-ffff-000000000001',
          size: HCAPTCHA_SIZE,
          theme: 'dark',
          callback: (token) => window.onCaptchaSuccess(token),
          'expired-callback': () => window.onCaptchaExpired(),
        });
      } catch (e) {
        // ignore render errors silently; message will appear on submit if needed
      }
    }
  };

  // Alerte si le script hCaptcha n'est pas chargé (bloqueur, réseau, etc.)
  setTimeout(() => {
    if (!window.hcaptcha && document.getElementById('hcaptcha-container')) {
      setMessage("Le captcha n'a pas pu se charger. Vérifiez votre connexion ou désactivez le bloqueur de contenu, puis rechargez la page.", 'error');
    }
  }, 2500);

  function setMessage(text, type) {
    messageEl.textContent = text;
    messageEl.className = '';
    if (type) messageEl.classList.add(type);
  }

  function validateEmail(value) {
    return /[^\s@]+@[^\s@]+\.[^\s@]+/.test(value);
  }

  function simulateServerVerification({ email, password, captcha }) {
    return new Promise((resolve, reject) => {
      setTimeout(() => {
        const isEmailOk = email === 'maxence.devaux@gmail.com';
        const isPasswordOk = password === 'MaxenceDevaux';
        const isCaptchaOk = Boolean(captcha);
        if (isEmailOk && isPasswordOk && isCaptchaOk) {
          resolve({ ok: true });
        } else {
          reject(new Error('Identifiants ou captcha invalide.'));
        }
      }, 600);
    });
  }

  form?.addEventListener('submit', async (e) => {
    e.preventDefault();
    setMessage('', '');

    const email = emailInput?.value?.trim() || '';
    const password = passwordInput?.value || '';

    if (!validateEmail(email)) {
      setMessage("Email invalide.", 'error');
      return;
    }
    if (!password) {
      setMessage("Le mot de passe est requis.", 'error');
      return;
    }
    // Gestion selon le mode
    if (!captchaToken) {
      if (HCAPTCHA_SIZE === 'invisible') {
        pendingLoginData = { email, password };
        if (window.hcaptcha && hcaptchaWidgetId !== null) {
          submitBtn.disabled = true;
          submitBtn.textContent = 'Vérification du captcha…';
          try {
            window.hcaptcha.execute(hcaptchaWidgetId);
          } catch (err) {
            pendingLoginData = null;
            setMessage('Impossible de lancer le captcha. Réessayez.', 'error');
            submitBtn.disabled = false;
            submitBtn.textContent = 'Se connecter';
          }
        } else {
          setMessage('Captcha non prêt. Merci de patienter une seconde et de réessayer.', 'error');
        }
      } else {
        setMessage('Merci de cocher le captcha ci-dessous.', 'error');
        try {
          document.getElementById('hcaptcha-container')?.scrollIntoView({ behavior: 'smooth', block: 'center' });
        } catch (_) {}
      }
      return;
    }

    continueLogin({ email, password });
  });

  async function continueLogin({ email, password }) {
    submitBtn.disabled = true;
    submitBtn.textContent = 'Connexion…';
    try {
      await simulateServerVerification({ email, password, captcha: captchaToken });
      setMessage('Connexion réussie !', 'success');
      setTimeout(() => {
        window.location.href = 'https://example.com';
      }, 900);
    } catch (err) {
      setMessage(err?.message || 'Une erreur est survenue.', 'error');
      if (window.hcaptcha) {
        try {
          if (hcaptchaWidgetId !== null) {
            window.hcaptcha.reset(hcaptchaWidgetId);
          } else {
            window.hcaptcha.reset();
          }
        } catch (_) {}
      }
      captchaToken = null;
    } finally {
      submitBtn.disabled = false;
      submitBtn.textContent = 'Se connecter';
    }
  }
})();

