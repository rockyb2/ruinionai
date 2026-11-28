import assert from 'node:assert/strict'
import { until, withBrowser } from './browser-helpers.mjs'

await withBrowser('meeting-alerts-smoke', async ({ command, evaluate, click, visibleText, errors, origin }) => {
  await command('Page.addScriptToEvaluateOnNewDocument', { source: `
    localStorage.setItem('ruinionai.access_token', 'fixture');
    const originalFetch = window.fetch.bind(window);
    window.api = {};
    window.fetch = (url, options) => {
      const path = String(url);
      if (!path.startsWith('/api/')) return originalFetch(url, options);
      window.api[path] = (window.api[path] || 0) + 1;
      const items = JSON.parse(localStorage.getItem('fixture-notifications') || '[]');
      if (path === '/api/auth/me') return Response.json({
        user: { id: 1 }, organization: { id: 2, name: 'Mon équipe' }, role: 'member',
      });
      if (path.startsWith('/api/organization/notifications?')) return Response.json({
        items, total: items.length, unread_count: items.filter(item => !item.is_read).length,
      });
      if (path.endsWith('/read')) {
        const id = Number(path.split('/').at(-2));
        const updated = items.find(item => item.id === id);
        updated.is_read = true;
        localStorage.setItem('fixture-notifications', JSON.stringify(items));
        return Response.json(updated);
      }
      if (path.endsWith('/report')) return new Response(new Blob(['Word test']));
      return Response.json([]);
    };
  ` })

  const ready = (id) => ({
    id, meeting_id: id, kind: 'meeting_report_ready', is_read: false,
    created_at: '2026-11-26T12:00:00Z',
    title: 'Votre compte rendu Word est prêt',
    message: 'Le document de la réunion « Réunion commerciale » est disponible.',
  })
  const failed = {
    ...ready(8), kind: 'meeting_processing_failed',
    title: 'Le traitement de votre réunion a échoué',
    message: 'Ouvrez la réunion pour reprendre le traitement.',
  }
  const publish = (items) => evaluate(`(() => {
    localStorage.setItem('fixture-notifications', ${JSON.stringify(JSON.stringify(items))});
    window.dispatchEvent(new Event('focus'));
  })()`)
  const noPopup = () => evaluate("!document.querySelector('.swal2-popup')")

  await command('Page.navigate', { url: origin + '/historique' })
  await until(() => evaluate("!!document.querySelector('[aria-label=Notifications]')"), 'espace de travail')
  await publish([ready(7)])
  await until(() => visibleText('Votre compte rendu Word est prêt'), 'Word prêt hors du détail de la réunion')
  await click('Plus tard')
  await until(noPopup, 'fermeture de l’alerte')
  await command('Page.reload')
  await until(() => evaluate("!!document.querySelector('[aria-label=Notifications]')"), 'retour après rechargement')
  assert.equal(await noPopup(), true)
  await click('Notifications')
  await until(() => visibleText('Votre compte rendu Word est prêt'), 'notification conservée dans la cloche')
  await evaluate("document.querySelector('dialog:modal').close()")

  await publish([ready(9), ready(7)])
  await until(() => visibleText('Télécharger le Word'), 'nouveau Word disponible')
  await click('Télécharger le Word')
  await until(() => evaluate("window.api['/api/organization/notifications/9/read'] === 1"), 'notification marquée comme lue')
  assert.equal(await evaluate("window.api['/api/meetings/9/report']"), 1)
  await until(noPopup, 'fin du téléchargement')

  await publish([failed, ready(10), ready(7)])
  await until(() => visibleText('Vos réunions ont du nouveau'), 'regroupement des nouveaux résultats')
  await click('Voir les notifications')
  await until(() => visibleText('Le traitement de votre réunion a échoué'), 'échec conservé dans la cloche')
  assert.deepEqual(errors, [])
})
