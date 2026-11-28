import assert from 'node:assert/strict'
import test from 'node:test'

import { describeError } from '../src/service/dialog.js'

test('dialog errors translate common HTTP statuses into clear French titles', () => {
  assert.equal(describeError({ status: 401 }).title, 'Connexion requise')
  assert.equal(describeError({ status: 413 }).title, 'Fichier trop volumineux')
  assert.equal(describeError({ status: 429 }).title, 'Trop de tentatives')
})

test('dialog errors hide technical browser messages', () => {
  const content = describeError(new TypeError('Failed to fetch'))

  assert.equal(content.title, 'Connexion impossible')
  assert.match(content.message, /connexion Internet/i)
  assert.doesNotMatch(content.message, /failed to fetch/i)
})

test('dialog errors preserve useful backend explanations', () => {
  const content = describeError({ status: 409, message: 'Cette adresse e-mail est déjà utilisée.' })

  assert.equal(content.title, 'Action impossible')
  assert.equal(content.message, 'Cette adresse e-mail est déjà utilisée.')
})
