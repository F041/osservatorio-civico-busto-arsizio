// Il sito si costruisce con Astro solo per le pagine (src/pages, con testata e piede in comune). Tutto il resto
// (css, js, img, vendor, data, revisione, il database dei pagamenti...) resta dov'è nella radice del repo, perché lo
// scrivono gli script Python e i workflow: a fine build si copia in dist/ così com'è, come pubblicava prima il sito.
import { defineConfig } from 'astro/config';
import { cp, readdir } from 'node:fs/promises';
import { fileURLToPath } from 'node:url';
import path from 'node:path';

const RADICE = fileURLToPath(new URL('.', import.meta.url));

// Cose del repo che non vanno sul sito: il codice di Astro, le dipendenze, e i file locali già esclusi da .gitignore
const ESCLUSI = new Set(['node_modules', 'src', 'dist', 'public', 'package.json', 'package-lock.json',
    'astro.config.mjs', 'GESTIONE-SICUREZZA.md']);
const fuori = rel => rel.split(path.sep).some(p => p === 'node_modules' || p === '__pycache__')
    || rel.startsWith(path.join('valutazione', 'dati'));

const copiaRadice = {
    name: 'copia-radice',
    hooks: {
        'astro:build:done': async ({ dir, logger }) => {
            const dist = fileURLToPath(dir);
            let n = 0;
            for (const voce of await readdir(RADICE)) {
                if (voce.startsWith('.') || ESCLUSI.has(voce) || voce.endsWith('.html')) continue;
                await cp(path.join(RADICE, voce), path.join(dist, voce), {
                    recursive: true,
                    filter: sorgente => !fuori(path.relative(RADICE, sorgente)),
                });
                n++;
            }
            logger.info(`copiate in dist ${n} voci della radice`);
        },
    },
};

export default defineConfig({
    site: 'https://f041.github.io',
    base: '/osservatorio-civico-busto-arsizio',
    // pagina.html, non pagina/index.html: gli indirizzi restano quelli di sempre
    build: { format: 'file' },
    // HTML leggibile come quello scritto a mano
    compressHTML: false,
    integrations: [copiaRadice],
    devToolbar: { enabled: false },
});
