// Links e funções futuras do site (AD-077): ícone ou botão só aparece com link ou flag ligada.
export type Rede = 'x' | 'facebook' | 'instagram' | 'youtube' | 'discord';
export type App = 'android' | 'ios';
export type BotaoTopo = 'postar' | 'notificacoes' | 'entrar';
/** `social`: likes e comentários no card (fase com login). */
export type Flag = BotaoTopo | 'social';

export interface Config {
	canal: string;
	/** Canal do WhatsApp; `null` ou vazio = nada aparece. */
	canalWhatsapp: string | null;
	redes: Record<Rede, string | null>;
	apps: Record<App, string | null>;
	flags: Record<Flag, boolean>;
}

export const CONFIG: Config = {
	canal: 'https://t.me/besaveofertas',
	canalWhatsapp: 'https://whatsapp.com/channel/0029VbEA9JxCnA81tf7PKY3T',
	redes: { x: null, facebook: null, instagram: null, youtube: null, discord: null },
	apps: { android: null, ios: null },
	flags: { postar: false, notificacoes: false, entrar: false, social: false }
};

/** Só as entradas com link, na ordem do objeto. */
export function comLink<K extends string>(
	links: Record<K, string | null>
): { chave: K; url: string }[] {
	return (Object.entries(links) as [K, string | null][])
		.filter((e): e is [K, string] => typeof e[1] === 'string' && e[1].trim() !== '')
		.map(([chave, url]) => ({ chave, url }));
}

/** Links da barra do canal: Telegram sempre; WhatsApp só com link (mesma regra de `comLink`). */
export function canaisBarra(
	c: Pick<Config, 'canal' | 'canalWhatsapp'>
): { nome: string; url: string }[] {
	const whatsapp = comLink({ whatsapp: c.canalWhatsapp })[0]?.url;
	return [
		{ nome: 'canal do Telegram', url: c.canal },
		...(whatsapp ? [{ nome: 'canal do WhatsApp', url: whatsapp }] : [])
	];
}

/** Botões do topo com flag ligada, na ordem de exibição. */
export function botoesLigados(flags: Record<Flag, boolean>): BotaoTopo[] {
	return (['postar', 'notificacoes', 'entrar'] as const).filter((f) => flags[f]);
}
