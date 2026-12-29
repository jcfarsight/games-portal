# Games portal

A private website for one person. It shows:

- **Free now:** games that can be claimed for free on Steam, Epic and GOG
- **New on Steam:** free games released in the last 30 days, newest first
- **My unfinished games:** owned Steam games with achievements still to earn

Every game has its official age ratings with the reasons, and links to fuller parents'
guides.

## How pictures are kept safe

The only pictures on the site are store covers, saved to our own storage after these
checks. The browser is told to refuse pictures from anywhere else.

| What Steam says about the game | What the site does |
| --- | --- |
| Adults only, frequent nudity or sexual content, or tagged Hentai | Never listed |
| Any other mature label, including violence | Plain tile |
| Tagged Anime, Nudity, Gore or similar (see `TILE_TAGS`) | Plain tile |
| Adult words in its name, description or rating reasons, or rated 17 and up | Plain tile |
| No labels, no tags, a failed lookup or any error | Plain tile |
| Everything clean | Cover |

Epic and GOG have no labels of their own, so their games are looked up on Steam. The names
have to be the same, and only one Steam game may have that name. Otherwise it's a plain tile.

**Hide this** on any picture hides it on every device and deletes our copy. Settings can turn
off all pictures.

This is only as good as Steam's labels. A game that was labelled wrongly can still show its
cover.

- To loosen the labels, for example to show covers of violent games, change `PICTURE_LABELS`
  in `collector/portal/config.py`.
- To look at the pictures themselves, for example with Amazon Rekognition, add a check to
  `PICTURE_CHECKS` in `collector/portal/covers.py`. It runs before a cover is saved.

## How it fits together

```
schedule -> collector (Lambda) -> S3 -> CloudFront (login) -> website
                                         |
                             Hide this -> api (Lambda)
```

| Folder | What's in it |
| --- | --- |
| `collector/` | Python that collects and checks games. Runs every 6 hours, and nightly for achievements. |
| `api/` | Python behind the Hide this button |
| `web/` | The website, in React and TypeScript |
| `infra/` | The AWS set-up, in Terraform |
| `scripts/` | Set-up and release |

There is one environment, production.

## Setting it up

You need Node 22 or later, Terraform 1.10 or later and the AWS CLI, all on your own computer.

1. Get a free Steam Web API key at <https://steamcommunity.com/dev/apikey>. Any domain name will
   do, such as `localhost`.
2. Find your 17-digit Steam ID on Steam, under **Account details**.
3. In Steam, set **Edit Profile > Privacy Settings > Game details** to Public. Steam won't share
   achievements otherwise.
4. Sign in to AWS in PowerShell, with the name of your own profile:

   ```powershell
   aws sso login --profile YOUR-PROFILE
   $env:AWS_PROFILE = "YOUR-PROFILE"
   ```

5. Run the set-up. It asks which account to use, stores the keys in AWS, and shows the site's
   password once.

   ```powershell
   node scripts/setup.mjs
   ```

6. Release. Terraform lists what it will make, and waits for you to type `yes`.

   ```powershell
   node scripts/release.mjs
   ```

The first release also makes `infra/.terraform.lock.hcl`. Commit it, so later releases use the
same versions.

To release a change later, repeat steps 4 and 6. To change the password, run
`node scripts/setup.mjs --new-login` and then release.

Steam's lists work without the key. Only the achievements page needs it.

## Good to know

- The Steam and Epic lists come from services those stores don't document, so they can change
  without notice. If one stops, the site says so and shows its last good list for three days.
- GOG has no list of its own. Its giveaways come from the public feeds of two Steam groups, which
  give no end date, so they are shown for three days after they're posted.
- Amazon's free games are a link for now. IsThereAnyDeal lists them and GOG's, but isn't giving
  out new keys until some time in 2027. The code for it is in `collector/portal/stores.py` and has
  only been tested against its documentation. It switches on when there is a key at
  `/games-portal/itad-key` in AWS Parameter Store.

## Tests

```
python -m pip install -r requirements-dev.txt
python -m pytest
cd web; npm ci; npm test; cd ..
node --test scripts/login.test.mjs
cd infra; terraform init -backend=false; terraform test
```

GitHub runs them on every push. It has no access to AWS.
