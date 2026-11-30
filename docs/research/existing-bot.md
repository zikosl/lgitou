# Bot Telegram li kayen (claude_telegram_bot): wach nakhdou menou

- Date: 2026-11-29. Qraya brk (read only): `tg.py`, `.claude/skills/telegram-search/SKILL.md`, `.gitignore`.
- Ma t-qraw-ch: `.env`, `*.session`, `downloads/`. Ma t-lanca walou, ma t-ktab walou temma.

## Wach ydir

`tg.py` = outil CLI Telethon, **session ta3 compte user** (compte ta3 Mounir b yeddou). `api_id` / `api_hash` mn `.env` f nafs dossier, session `account` f nafs dossier.

| Commande | Wach tqra |
|---|---|
| `login` | login interactif (numero, code, 2FA) |
| `channels`, `dialogs` | liste ta3 ga3 les chats: users, groupes, canaux |
| `contacts` | les contacts ta3 compte |
| `messages <chat> [n]` | akher n messages, b ism l-mursil |
| `photos <chat> [n]` | tsaouer ta3 akher 200 message |
| `search <q...>` | recherche globale f **ga3 les chats**, 50 resultat l koul mot |
| `download <chat> <ids>` | tsaouer ta3 messages m3aynin |

Skill `telegram-search`: tsouira ta3 produit, mots clés AR/FR/EN, `search`, `download`, comparaison b l-3in, jawab f Telegram. Fih regle prix: "100 alf" = 100 000 centimes = 1 000 DA. Posts qdem men ~3 chhour y-t-marqaw "momken qdam".

`.gitignore`: `.env`, `*.session`, `*.session-journal`. `downloads/` machi mektoub fih.

## Wach nakhdou

| Haja | Fin f Lguitou |
|---|---|
| `iter_messages(entity, ...)` | `ingest/lguitou_ingest/telethon_source.py` (b `min_id` / `offset_id` bach ykemmel mn win hbes) |
| `download_media` | nafs fichier, f memoire, mn b3d `inspect_image` + SHA-256 ta3na |
| `connect()` + `is_user_authorized()` bla prompt | ida session machi autorisée: t-hbes, ma tsawel 3la walou |
| stdout UTF-8 | deja f `__main__.py` |
| "100 alf" = 1 000 DA | note l extraction (task 07) w l eval. Khass tethbet 3la posts haqiqiyin; hadi convention f skill, machi qa3ida mou-akkda |

## Wach ma nakhdouch, w 3lach

| Haja | 3lach |
|---|---|
| Fichier session | session user = acces kamel l compte: chats privés, contacts, messages. **Ma n-3awdou nesta3mlouh abadan**, ma n-copiyiwh-ch, ma n-qrawh-ch |
| `.env` ta3ou | secrets ta3 projet akhor. Lguitou: `TELEGRAM_API_ID` / `TELEGRAM_API_HASH` mn environnement brk |
| `search` globale (`iter_messages(None, search=...)`) | tqra f les chats privés w les groupes. Architecture: canaux publics brk |
| `dialogs`, `contacts`, `channels` | data ta3 nass ma 3endhoum hta 3ilaqa b l-produit |
| Chat b titre (`d.name`) wela id numerique | yfteh bab l chat privé. Lguitou: username public brk, kima `channels.py` |
| Ism l-mursil | data personnelle, ma nehtajouhach |
| `m.text` | Telethon yrje3 texte formaté (markdown). Lguitou yakhod texte brut (`raw_text`) bach yqreb l parser `t.me/s` |
| Bla gestion FloodWait, bla resume, bla albums (`grouped_id`) | lazem f collector: cooldown, `last_message_id`, `backfill_before` |
| Dossier `downloads/` | Lguitou: `/data/` (gitignored), noms = SHA-256 |

## Ma t-hbetch

- Architecture: **compte dédié** (SIM wahdou), 2 comptes max. Compte user ta3 Mounir ma yedkholch f collector.
- Décision 0004: Telethon "yestenna" (veto juriste). Code ta3 `telethon_source.py` ma y-connecta bla `LGUITOU_ALLOW_TELETHON=1`, w had variable ma tsetat f hta blassa.
- Ida bot l-qdim yb9a yekhdem: session ta3ou t-b9a barra mn repo, VPS w backups ta3 Lguitou.
