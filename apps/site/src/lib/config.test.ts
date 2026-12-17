import { describe, expect, it } from 'vitest';
import { CONFIG, botoesLigados, canaisBarra, comLink } from './config.ts';
import type { Config } from './config.ts';

const com = (m: Partial<Config>): Config => ({ ...CONFIG, ...m });

describe('config', () => {
	// CFG-03
	it('padrão: canal do Telegram, nenhum link de rede/app, flags desligadas', () => {
		expect(CONFIG.canal).toBe('https://t.me/besaveofertas');
		expect(Object.values(CONFIG.redes).every((v) => v === null)).toBe(true);
		expect(Object.keys(CONFIG.redes).sort()).toEqual([
			'discord',
			'facebook',
			'instagram',
			'x',
			'youtube'
		]);
		expect(CONFIG.apps).toEqual({ android: null, ios: null });
		expect(CONFIG.flags).toEqual({
			postar: false,
			notificacoes: false,
			entrar: false,
			social: false
		});
	});

	it('canal do WhatsApp; vazio ou null não gera link', () => {
		expect(CONFIG.canalWhatsapp).toBe('https://whatsapp.com/channel/0029VbEA9JxCnA81tf7PKY3T');
		expect(comLink({ whatsapp: CONFIG.canalWhatsapp })).toHaveLength(1);
		expect(comLink({ whatsapp: null })).toEqual([]);
		expect(comLink({ whatsapp: ' ' })).toEqual([]);
	});

	// CFG-01
	it('esconde redes e apps sem link', () => {
		expect(comLink(CONFIG.redes)).toEqual([]);
		expect(comLink(CONFIG.apps)).toEqual([]);
		const c = com({
			redes: { ...CONFIG.redes, instagram: 'https://instagram.com/besave' },
			apps: { android: null, ios: 'https://apps.apple.com/app/besave' }
		});
		expect(comLink(c.redes)).toEqual([{ chave: 'instagram', url: 'https://instagram.com/besave' }]);
		expect(comLink(c.apps)).toEqual([{ chave: 'ios', url: 'https://apps.apple.com/app/besave' }]);
	});

	it('link vazio conta como sem link', () => {
		expect(comLink({ x: '', youtube: '  ' })).toEqual([]);
	});

	// CFG-02
	it('esconde botões de flag desligada', () => {
		expect(botoesLigados(CONFIG.flags)).toEqual([]);
		expect(botoesLigados({ ...CONFIG.flags, entrar: true, postar: true })).toEqual([
			'postar',
			'entrar'
		]);
	});

	// BSV79-01/02: barra do canal
	it('barra: Telegram e depois WhatsApp quando há link', () => {
		expect(canaisBarra(CONFIG)).toEqual([
			{ nome: 'canal do Telegram', url: 'https://t.me/besaveofertas' },
			{ nome: 'canal do WhatsApp', url: 'https://whatsapp.com/channel/0029VbEA9JxCnA81tf7PKY3T' }
		]);
	});

	it('barra: sem WhatsApp (null ou vazio) fica só o Telegram', () => {
		const so = [{ nome: 'canal do Telegram', url: 'https://t.me/besaveofertas' }];
		expect(canaisBarra(com({ canalWhatsapp: null }))).toEqual(so);
		expect(canaisBarra(com({ canalWhatsapp: '' }))).toEqual(so);
		expect(canaisBarra(com({ canalWhatsapp: '  ' }))).toEqual(so);
	});
});
