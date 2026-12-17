<script lang="ts" module>
	/** Lida antes da pintura por um script em app.html (sem piscar ao recarregar). */
	export const CHAVE_BARRA = 'besave:barra-canal';
</script>

<script lang="ts">
	import { CONFIG, canaisBarra } from '#lib/config.ts';

	const canais = canaisBarra(CONFIG);

	function fechar() {
		document.documentElement.dataset.barraFechada = '';
		try {
			localStorage.setItem(CHAVE_BARRA, 'fechada');
		} catch {
			// Sem localStorage: fecha só nesta página.
		}
	}
</script>

<div
	class="relative flex items-center justify-center bg-marca py-2 pr-11 pl-3.5 text-center text-xs text-white sm:text-[13px] [html[data-barra-fechada]_&]:hidden"
	data-barra-canal
>
	<p>
		Receba as ofertas primeiro
		{#each canais as c, i (c.url)}{i > 0 ? ' ou ' : ''}no nosso
			<a class="font-bold underline underline-offset-2" href={c.url} target="_blank" rel="noopener"
				>{c.nome}</a
			>{/each}
	</p>
	<button
		type="button"
		class="absolute top-1/2 right-1.5 grid size-8 meio-y place-items-center rounded-full text-lg leading-none hover:bg-marca-escura"
		aria-label="Fechar aviso do canal"
		onclick={fechar}>×</button
	>
</div>
