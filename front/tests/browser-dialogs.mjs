import assert from 'node:assert/strict'
import { until, withBrowser } from './browser-helpers.mjs'

await withBrowser('dialogs-smoke', async ({ command, evaluate, click, visibleText, errors, origin }) => {
  await command('Page.addScriptToEvaluateOnNewDocument', { source: `
    const fetchOriginal = window.fetch.bind(window);
    window.fetch = (url, options) => {
      if (!String(url).includes('/api/')) return fetchOriginal(url, options);
      return Promise.resolve(Response.json({ detail: 'Adresse e-mail ou mot de passe incorrect.' }, { status: 401 }));
    };
  ` })
  await command('Page.navigate', { url: origin + '/connexion' })
  await until(() => visibleText('Mot de passe'), 'formulaire de connexion')
  await evaluate(`(() => {
    const form = document.querySelector('form');
    for (const [type, value] of [['email', 'test@example.com'], ['password', 'motdepasse']]) {
      const input = form.querySelector('input[type="' + type + '"]');
      input.value = value;
      input.dispatchEvent(new Event('input', { bubbles: true }));
    }
    form.requestSubmit();
  })()`)
  await until(() => evaluate("document.querySelector('.swal2-html-container')?.textContent.includes('mot de passe incorrect')"), 'erreur de connexion')
  assert.equal(await evaluate("document.querySelectorAll('.swal2-popup').length"), 1)
  await click('J’ai compris')
  await until(() => evaluate("!document.querySelector('.swal2-popup')"), 'fermeture')

  await evaluate(`(async () => {
    const dialog = document.createElement('dialog');
    dialog.style.cssText = 'margin:auto; width:300px; height:150px; overflow:auto';
    dialog.innerHTML = '<button>Action de départ</button>';
    document.body.append(dialog);
    dialog.showModal();
    const { confirmAction } = await import('/src/service/dialog.js');
    window.confirmResult = confirmAction({
      title: 'Révoquer cette invitation ?',
      message: 'Le lien sera désactivé.',
      confirmLabel: 'Révoquer',
    });
  })()`)
  await until(() => evaluate("!!document.querySelector('dialog:modal .swal2-popup')"), 'confirmation dans la fenêtre native')
  assert.equal(await evaluate("document.activeElement.textContent"), 'Annuler')
  assert.equal(await evaluate(`(() => {
    const button = document.activeElement;
    const rect = button.getBoundingClientRect();
    return document.elementFromPoint(rect.x + rect.width / 2, rect.y + rect.height / 2) === button;
  })()`), true)
  await command('Input.dispatchKeyEvent', { type: 'rawKeyDown', key: 'Escape', code: 'Escape', windowsVirtualKeyCode: 27 })
  assert.equal(await evaluate('window.confirmResult'), false)
  assert.equal(await evaluate("!!document.querySelector('dialog:modal')"), true)
  assert.deepEqual(errors, [])
})
