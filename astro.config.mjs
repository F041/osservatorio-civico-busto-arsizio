// Il sito si costruisce con Astro solo per le pagine (src/pages, con testata e piede in comune). Tutto il resto
// (css, js, img, vendor, data, revisione, il database dei pagamenti...) resta dov'è nella radice del repo, perché lo
// scrivono gli script Python e i workflow: a fine build si copia in dist/ così com'è, come pubblicava prima il sito.
import { defineConfig } from 'astro/config';
import { cp, readdir, readFile, writeFile } from 'node:fs/promises';
import { fileURLToPath } from 'node:url';
import path from 'node:path';

const RADICE = fileURLToPath(new URL('.', import.meta.url));
// Con il dominio nuovo si cambiano solo queste due righe: indirizzi canonici, anteprime e sitemap le seguono
const SITO = 'https://f041.github.io';
const BASE = '/osservatorio-civico-busto-arsizio';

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

// sitemap.xml per i motori di ricerca: le pagine di primo livello in dist, tranne quelle con noindex (le pagine di
// revisione e i vecchi indirizzi che rimandano a quelli nuovi). Si consegna a Google da Search Console; un robots.txt
// che la indichi deve stare nella radice del dominio, quindi arriva solo con il dominio nuovo
const sitemap = {
    name: 'sitemap',
    hooks: {
        'astro:build:done': async ({ dir, logger }) => {
            const dist = fileURLToPath(dir);
            const radice = new URL(BASE.replace(/\/?$/, '/'), SITO);
            const indirizzi = [];
            for (const voce of (await readdir(dist)).sort()) {
                if (!voce.endsWith('.html')) continue;
                const html = await readFile(path.join(dist, voce), 'utf8');
                if (/<meta[^>]*name="robots"[^>]*noindex/i.test(html)) continue;
                indirizzi.push(new URL(voce === 'index.html' ? '' : voce, radice).href);
            }
            const righe = indirizzi.map(u => `  <url><loc>${u}</loc></url>`);
            await writeFile(path.join(dist, 'sitemap.xml'), ['<?xml version="1.0" encoding="UTF-8"?>',
                '<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">', ...righe, '</urlset>', ''].join('\n'));
            logger.info(`sitemap.xml con ${indirizzi.length} pagine`);
        },
    },
};

export default defineConfig({
    site: SITO,
    base: BASE,
    // pagina.html, non pagina/index.html: gli indirizzi restano quelli di sempre
    build: { format: 'file' },
    // HTML leggibile come quello scritto a mano
    compressHTML: false,
    integrations: [copiaRadice, sitemap],
    devToolbar: { enabled: false },
});
