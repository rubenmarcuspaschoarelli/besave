// BSV-79: barra do canal com Telegram e WhatsApp; links dos canais abrem em nova aba.
import { expect, test } from '@playwright/test';
import { servir } from './fixtura.ts';

const TELEGRAM = 'https://t.me/besaveofertas';
const WHATSAPP = 'https://whatsapp.com/channel/0029VbEA9JxCnA81tf7PKY3T';
const FRASE = 'Receba as ofertas primeiro no nosso canal do Telegram ou no nosso canal do WhatsApp';

for (const rota of ['/', '/elas/']) {
	test.describe(rota, () => {
		test.beforeEach(async ({ page }) => {
			await servir(page);
			await page.goto(rota);
		});

		// BSV79-01
		test('barra: frase inteira e os dois links, nessa ordem', async ({ page }) => {
			const barra = page.locator('[data-barra-canal]');
			const texto = await barra.locator('p').innerText();
			expect(texto.replace(/\s+/g, ' ').trim()).toBe(FRASE);
			const tg = barra.getByRole('link', { name: 'canal do Telegram', exact: true });
			const wa = barra.getByRole('link', { name: 'canal do WhatsApp', exact: true });
			await expect(tg).toHaveAttribute('href', TELEGRAM);
			await expect(wa).toHaveAttribute('href', WHATSAPP);
			const hrefs = await barra
				.locator('a')
				.evaluateAll((as) => as.map((a) => a.getAttribute('href')));
			expect(hrefs).toEqual([TELEGRAM, WHATSAPP]);
		});

		// BSV79-03
		test('6 links de canal em nova aba com noopener; links internos não', async ({ page }) => {
			const lugares = [
				page.locator('[data-topo]'),
				page.locator('footer'),
				page.locator('[data-barra-canal]')
			];
			let total = 0;
			for (const lugar of lugares) {
				for (const nome of [/canal do Telegram/i, /canal do WhatsApp/i]) {
					const a = lugar.getByRole('link', { name: nome });
					await expect(a).toHaveCount(1);
					await expect(a).toHaveAttribute('target', '_blank');
					await expect(a).toHaveAttribute('rel', /(^|\s)noopener(\s|$)/);
					total++;
				}
			}
			expect(total).toBe(6);

			const marca = page.locator('[data-topo]').getByRole('link', { name: 'Besave', exact: true });
			await expect(marca).toHaveCount(1);
			await expect(marca).not.toHaveAttribute('target', /.*/);
			const desejos = page.locator('footer').getByRole('link', { name: 'Lista de desejos' });
			await expect(desejos).not.toHaveAttribute('target', /.*/);
			const comNovaAba = await page
				.locator('a[target="_blank"]')
				.evaluateAll((as) => as.map((a) => a.getAttribute('href')));
			expect(comNovaAba.sort()).toEqual([
				TELEGRAM,
				TELEGRAM,
				TELEGRAM,
				WHATSAPP,
				WHATSAPP,
				WHATSAPP
			]);
		});

		// BSV79-04
		test('fechar esconde a barra e grava besave:barra-canal', async ({ page }) => {
			const barra = page.locator('[data-barra-canal]');
			await expect(barra).toBeVisible();
			await page.getByRole('button', { name: 'Fechar aviso do canal' }).click();
			await expect(barra).toBeHidden();
			expect(await page.evaluate(() => localStorage.getItem('besave:barra-canal'))).toBe('fechada');
		});

		// BSV79-05
		test('360 px: sem rolagem horizontal e × sem cobrir o link do WhatsApp', async ({ page }) => {
			await page.setViewportSize({ width: 360, height: 800 });
			const fechar = page.getByRole('button', { name: 'Fechar aviso do canal' });
			await expect(fechar).toBeVisible();
			const b = await fechar.boundingBox();
			const w = await page
				.locator('[data-barra-canal]')
				.getByRole('link', { name: 'canal do WhatsApp' })
				.boundingBox();
			expect(b && w).toBeTruthy();
			if (!b || !w) return;
			const cruza =
				b.x < w.x + w.width && w.x < b.x + b.width && b.y < w.y + w.height && w.y < b.y + b.height;
			expect(cruza).toBe(false);
			expect(await page.evaluate(() => document.documentElement.scrollWidth)).toBeLessThanOrEqual(
				360
			);
		});
	});
}
