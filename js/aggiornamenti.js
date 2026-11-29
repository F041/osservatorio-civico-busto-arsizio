// Pagina Rimani aggiornato: mostra l'indirizzo del feed di questo sito e lo copia (richiesta dell'utente del 29/11/2026)
const campo = document.getElementById('feed-indirizzo');
const stato = document.getElementById('feed-stato');
campo.value = new URL('feed.xml', location.href).href;
campo.addEventListener('focus', () => campo.select());

document.getElementById('feed-copia').addEventListener('click', async () => {
    try {
        await navigator.clipboard.writeText(campo.value);
        stato.textContent = 'Indirizzo copiato. Ora incollalo nell\'app.';
    } catch {
        campo.select();
        stato.textContent = 'Non riesco a copiarlo da qui: l\'indirizzo è selezionato, copialo tenendoci il dito sopra o con Ctrl e C.';
    }
});
