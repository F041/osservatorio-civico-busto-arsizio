// Pagina Rimani aggiornato: mostra l'indirizzo del feed scelto e lo copia (richiesta dell'utente del 29/11/2026). Dal
// 03/12/2026 i feed sono uno per sezione (feed.xml per Sicurezza, feed-manutenzione.xml): la scelta cambia l'indirizzo
// e le email già scritte per RSS by email. Senza JavaScript restano quelli di Sicurezza, scritti nella pagina.
const campo = document.getElementById('feed-indirizzo');
const stato = document.getElementById('feed-stato');
const EMAIL = { 'add@rssby.email': 'iscriviti', 'unsubscribe@rssby.email': 'disiscriviti' };

function scegli(file) {
    const indirizzo = new URL(file, location.href).href;
    campo.value = indirizzo;
    stato.textContent = '';
    for (const a of document.querySelectorAll('a[href^="mailto:"]')) {
        const destinatario = a.getAttribute('href').slice('mailto:'.length).split('?')[0];
        if (EMAIL[destinatario]) a.href = `mailto:${destinatario}?body=${encodeURIComponent(indirizzo)}`;
    }
}

for (const radio of document.querySelectorAll('input[name="feed"]')) {
    radio.addEventListener('change', () => { if (radio.checked) scegli(radio.value); });
}
scegli(document.querySelector('input[name="feed"]:checked')?.value ?? 'feed.xml');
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
