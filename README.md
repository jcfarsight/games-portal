# Games portal

A website for one person, at <https://jcfarsight.github.io/games-portal/>. The page and this
code are public, but everything in it is behind a password. It shows:

- **Free now:** games that can be claimed for free on Steam, Epic and GOG
- **New on Steam:** free games released in the last 30 days, newest first, up to 600
- **My unfinished games:** owned Steam games with achievements still to earn, which ones are
  left, and what's known about getting them

Every game has its official age ratings with the reasons, and links to fuller parents'
guides.

## How pictures are kept safe

The only pictures on the site are store covers, saved to our own storage after these
checks. The browser is told to refuse pictures from any other site.

| What Steam says about the game | What the site does |
| --- | --- |
| Labelled adults only or frequent nudity or sexual content, tagged Hentai, or an adult title | Never listed |
| Labelled some nudity or sexual content, or with a label this site doesn't know | Plain tile |
| Tagged Nudity, Sexual Content, Anime or similar (see `TILE_TAGS`) | Plain tile |
| Sexual words in its name, descriptions, developer's note or rating reasons, except as below | Plain tile |
| Rated adults only (AO or X18+), or refused a rating without violence as the reason | Plain tile |
| Marked mature or rated 17 and over, with no reason given | Plain tile |
| No labels, no tags, or never successfully checked | Plain tile |
| Everything else, violent games included | Cover |

**Mature with no reason given:** Steam's "general mature content" label, an 18 rating and words
like "mature themes" don't say whether they mean violence or sex. The cover only shows when
something does say, and it isn't sexual: Steam's violence label or tags, the developer's note, or
the reasons from a board that rated the game 15 or over. "No violence" doesn't count as a reason.

**One board against the rest:** Taiwan's and Brazil's boards write "Sex" or "Sexual content"
without saying how much, even for something mild. That doesn't hide a cover when all of this is true:

- it's the only sexual sign anywhere, in the labels, tags, texts and all other ratings
- the board says no more than that about it (so "Nudity" still counts), and gives another reason,
  such as violence, for its rating
- North America's board (ESRB) has rated the game and gives its reasons, with nothing sexual in them
- no reason from any board is vague or unknown to this site, and neither Steam nor the developer
  marks the game mature without saying why
- if any board says 17 or over, so does ESRB

ESRB decides because it usually lists even mild suggestive themes, which PEGI and Australia's board
often leave out. If ESRB hasn't rated the game, the cover stays hidden.

A tile shows the name, ratings and links, without the description.

Labels and tags are read again on every run. Store pages are read again about once a day for
free games, and every few days for owned ones. If Steam's
store pages stop answering, the last good answer counts for seven days, and then the cover
goes.

Epic and GOG have no labels of their own, so their games are looked up on Steam. The names
have to be the same. If two Steam games share the name, the game gets a plain tile, unless the
post about it links to one of them.

**Hide this** on any picture deletes our copy and hides it on every device. A page that's already
open somewhere else catches up when you go back to it. Settings can turn off all pictures.

What this can't do:

- Nothing looks at the pictures themselves, so a game Steam labelled wrongly can still show its
  cover.
- If ESRB missed something and only Taiwan's or Brazil's board caught it, the cover can show.
- Steam works out some ages itself from a questionnaire, and gives harmless games an 18. Those
  ages are ignored. The reasons that come with them still count.
- An adult game can be listed by name if Steam's labels can't be reached. It never gets a picture.

To change it:

- To hide covers of violent games as well, and of everything marked mature or rated 17 and over,
  set `SHOW_VIOLENT` to `False` in `collector/portal/config.py`.
- To let one board hide a cover by itself again, empty `BROAD_BOARDS` in the same file.
- To add a word that should count as sexual, put it in `collector/portal/words.py`.
- To look at the pictures themselves, for example with Amazon Rekognition, add a check to
  `PICTURE_CHECKS` in `collector/portal/covers.py`. Covers that are already saved go through it
  too.

## What's left in each game

Every night, a job fills in from Steam's Web API the achievements left in each unfinished game: the name,
Steam's description, how many of the game's players have it, and the best rated guides. Nobody
has checked any of that, so it only ever leads to a "may":

| Label | What it rests on |
| --- | --- |
| **May be broken** | Steam shows 0.0% of players have it, in a game where at least 1% have another one. A low percentage alone means rare, so it gets no label. |
| **May need DLC** | The achievement's name or description names one of the game's DLC. |
| **Broken**, or **May be broken** with a reason | Somebody looked it up. The reason, the sources and the day are shown with it. |
| **Needs DLC** | The same. |
| No label, and "Nobody has looked up…" | Nothing is known either way. |

Each game is asked about again when you earn something in it, when its DLC changes, and every 30
days. After a fix to how games are looked up, raise `LOOK_UP_VERSION` in
`collector/portal/left.py`, and they are all asked about again.

There are no achievement pictures. Names and descriptions with sexual words are held back, with
the same word list as the covers, and so are guides with them in the title.

### Looking things up

Hints, and whether something is really broken, are in guides and forum threads. Steam's
[agreement](https://store.steampowered.com/subscriber_agreement/) rules out programs using its
pages (the Web API has its own terms), and the robots file of Steam Hunters, which tracks this,
turned away the program that tried it. So the nightly job reads no guides, forums or trackers. Instead, **Hints, broken achievements and DLC** on the page makes a file of what still
needs looking up, up to 20 games at a time. Somebody, such as Claude, reads up on them and sends a file back:

```json
{
  "version": 1,
  "games": {
    "10": {
      "ACH_LAST_TRAIN": {
        "checked": "2027-01-31",
        "hint": "Stay on the coast line until it ends.",
        "broken": "maybe",
        "why": "Three players say it stopped working after the March 2024 update.",
        "addon": null,
        "sources": [{ "title": "Bug thread", "url": "https://steamcommunity.com/app/10/discussions/0/1/" }]
      }
    }
  }
}
```

Only `checked` is always needed. `broken` is `yes`, `maybe` or `no`. `addon` is
`{ "name": "...", "appid": 123 }`, or `null` when no DLC is needed. Anything that wasn't found out
is left out, and stays unknown on the page. `api/research.py` refuses a file that calls something
broken without a `why`, or gives a hint, a fault or a DLC without a source. Hints are written in the writer's
own words, with a link to the guide they came from.

A new file adds to what's there, and replaces what it has in common with it. Neither file belongs
in this repository, because they show which games you own.

## How it fits together

```
page (GitHub Pages) -> CloudFront (login) -> S3 <- collector (Lambda) <- schedule
                                          -> api (Lambda), for the buttons
```

| Folder | What's in it |
| --- | --- |
| `collector/` | Python that collects and checks games. Runs every 6 hours, and twice a night for achievements. |
| `api/` | Python behind Hide this and the research file |
| `web/` | The page, in React and TypeScript. GitHub publishes it after every push to `main`, once the tests pass. |
| `infra/` | The AWS set-up, in Terraform |
| `scripts/` | Set-up and release |

There is one environment, production.

## What's public and what isn't

- **Public:** this repository, the empty page, and the AWS address it talks to.
- **Behind the password:** the game lists, your Steam library, the achievements left in it, the
  research, the covers and the list of pictures you've hidden. CloudFront checks the password before anything in AWS answers.
- **Only on your computer or in AWS:** the Steam key and ID, the AWS account number, and a hash of
  the password.

The password is random and 25 characters long, so guessing it isn't practical. The page keeps it
in the browser until you sign out in Settings, though Safari forgets it after a week without a
visit. Browsers share that storage between all pages on `jcfarsight.github.io`, so any script
running on another of your pages there could read it, see your lists, and change what's hidden or the research.
Only put scripts you trust on those.

## Setting it up

You need Git, Node 22.12 or later, Terraform 1.10 or later and the AWS CLI, all on your own
computer.

On GitHub, once:

1. Make the repository public, under **Settings > General > Danger Zone**. GitHub's free plan only
   publishes pages from public repositories.
2. Under **Settings > Pages**, set **Source** to **GitHub Actions**.

Then on your computer, in PowerShell. Start with the newest code, in your copy of this repository
(on a new computer, `git clone https://github.com/jcfarsight/games-portal` makes one):

```powershell
git switch main
git pull
```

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
   password once. Save it in your password manager.

   ```powershell
   node scripts/setup.mjs
   ```

6. Release. Terraform lists what it will make, and waits for you to type `yes`.

   ```powershell
   node scripts/release.mjs
   ```

7. The first release writes the AWS address to `web/aws.json`, and Terraform's versions to
   `infra/.terraform.lock.hcl`. Commit both and push. The first two lines keep your own email
   address out of the public history:

   ```powershell
   git config user.name jcfarsight
   git config user.email jcfarsight@users.noreply.github.com
   git add web/aws.json infra/.terraform.lock.hcl
   git commit -m "Connect the page to AWS"
   git push
   ```

GitHub tests that push and publishes the page a few minutes later. The **Actions** tab shows how
it's going, and **Run workflow** there tries again.

To release a change later, merge it, and GitHub publishes the page. If `collector/`, `api/` or
`infra/` changed too, run `git pull` and repeat steps 4 and 6. To change the password, run
`node scripts/setup.mjs --new-login` and then release.

Steam's lists work without the key. Only the achievements page needs it.

To release from a second computer, copy `infra/settings.auto.tfvars` and `infra/backend.hcl` to
it. They aren't in GitHub. Running the set-up there works too, but it makes a new password.

## Good to know

- The Steam and Epic lists come from services those stores don't document, so they can change
  without notice. If one stops, the site says so and shows its last good list for three days.
- GOG has no list of its own. Its giveaways come from the public feeds of two Steam groups, which
  give no end date, so they are shown for three days after they're posted.
- Amazon's free games are a link for now. IsThereAnyDeal lists them and GOG's, but isn't giving
  out new keys until early 2027. The code for it is in `collector/portal/stores.py` and has
  only been tested against its documentation. It switches on when there is a key at
  `/games-portal/itad-key` in AWS Parameter Store.

- Store page details and the two group feeds come from Steam addresses outside its Web API, which
  its agreement doesn't clearly allow programs to read. Without them there are no age ratings,
  covers, DLC labels or GOG giveaways.

## Tests

```
python -m pip install -r requirements-dev.txt
python -m pytest
cd web; npm ci; npm test; cd ..
node --test scripts/login.test.mjs scripts/check.test.mjs
cd infra; terraform init -backend=false; terraform test
```

GitHub runs them on every push. It has no access to AWS.
