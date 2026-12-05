import { expect, it } from 'vitest';
import application from '../src/application-config';

it('déclare une application Kerix valide avec un identifiant stable pour les mises à jour', () => {
  expect(application.success).toBe(true);
  expect(application.config).toMatchObject({
    displayName: 'Couverture Kerix',
    universalIdentifier: '60216d6d-161f-46f3-9517-444819eeb4d6',
  });
});
