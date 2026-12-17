// Link do canal do WhatsApp no topo e no rodapé (BSV-76) e na barra (BSV-79). A 404 fica só com o Telegram.
import { expect, test } from '@playwright/test';
import { servir } from './fixtura.ts';

const LINK = 'https://whatsapp.com/channel/0029VbEA9JxCnA81tf7PKY3T';

for (const rota of ['/', '/elas/']) {
	test(`${rota}: WhatsApp no topo e no rodapé, depois do Telegram`, async ({ page }) => {
		await servir(page);
		await page.goto(rota);
		const topo = page.locator('[data-topo]');
		const wa = topo.getByRole('link', { name: 'Canal do WhatsApp' });
		await expect(wa).toBeVisible();
		await expect(wa).toHaveAttribute('href', LINK);
		await expect(wa).toHaveAttribute('rel', 'noopener');
		const caixa = await wa.boundingBox();
		expect(caixa?.width).toBeGreaterThanOrEqual(36);
		expect(caixa?.height).toBeGreaterThanOrEqual(36);
		const ordem = await topo
			.locator('[data-icones] a')
			.evaluateAll((as) => as.map((a) => a.getAttribute('aria-label')));
		expect(ordem.indexOf('Canal do WhatsApp')).toBe(ordem.indexOf('Canal do Telegram') + 1);

		const rodape = page.locator('footer');
		await expect(rodape.getByRole('link', { name: 'Canal do WhatsApp' })).toHaveAttribute(
			'href',
			LINK
		);
		await expect(rodape.getByRole('link', { name: 'Canal do WhatsApp' })).toHaveAttribute(
			'rel',
			'noopener'
		);
		const itens = await rodape.locator('li a').allTextContents();
		expect(itens.indexOf('Canal do WhatsApp')).toBe(itens.indexOf('Canal do Telegram') + 1);

		// BSV-79 mudou a spec: a barra passa a ter o link do WhatsApp (antes exigia 0).
		await expect(page.locator('[data-barra-canal]').locator(`a[href="${LINK}"]`)).toHaveCount(1);
	});
}

test('360 px: ícones na linha da marca, sem rolagem horizontal', async ({ page }) => {
	await page.setViewportSize({ width: 360, height: 800 });
	await servir(page);
	await page.goto('/');
	const marca = await page.locator('[data-topo] a[href="/"]').first().boundingBox();
	const wa = await page
		.locator('[data-topo]')
		.getByRole('link', { name: 'Canal do WhatsApp' })
		.boundingBox();
	expect(marca && wa).toBeTruthy();
	expect(
		Math.abs((wa?.y ?? 0) + (wa?.height ?? 0) / 2 - ((marca?.y ?? 0) + (marca?.height ?? 0) / 2))
	).toBeLessThan(24);
	expect((wa?.x ?? 0) + (wa?.width ?? 0)).toBeLessThanOrEqual(360);
	expect(await page.evaluate(() => document.documentElement.scrollWidth)).toBeLessThanOrEqual(360);
});

test('404: o conteúdo só tem o Telegram', async ({ page }) => {
	await page.goto('/404.html');
	await expect(page.locator('main a[href*="whatsapp"]')).toHaveCount(0);
});
