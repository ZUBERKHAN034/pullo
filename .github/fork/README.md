# Fork sync and releases

`fork-sync.yml` checks upstream every hour at minute 23 and can be run manually in Actions. GitHub may delay scheduled runs and may disable schedules in inactive public repositories after 60 days.

It merges upstream main and newly published upstream release tags into fork main using ordinary Git merges. It never resets, force pushes, or automatically chooses a side in conflicts. Conflicts fail the run before pushing; resolve them locally and rerun. Successful merges retain the fork's commit history, but overlapping behavior changes may still need human review.

The merged source must pass the Swift build, tests, Xcode app build, and archive extraction/signature checks before it is pushed. If main changes during the build, the normal push rejects the race and the next run retries. Build/release work is in the same workflow because pushes using GITHUB_TOKEN do not trigger ordinary push workflows.

Each new merged fork commit produces a `fork-sync-<sha>` prerelease. Each upstream release published on or after v0.12.2 produces a `fork-release-<upstream release ID>` release; upstream prereleases remain prereleases. Historical releases before v0.12.2 are not backfilled. All pending release events are checked, including when main has not changed. Already published tags prevent duplicates and failed builds/publications retry next run. Re-editing an existing upstream release does not produce another fork release.

Assets contain the merged fork main at build time, including any newer main changes, rather than reproducing upstream tag binaries. Fork tags use a separate namespace from upstream's v-prefixed tags. Every release records the exact built commit and upstream reference. The original Apple-signed release workflow runs only in the original repository.

Pullo.zip preserves the app's executable permissions, framework symlinks and outer Pullo.app directory. Pullo.dmg contains Pullo.app and an Applications shortcut. The app uses ad-hoc signing, without notarization or Developer ID secrets. Fork packages disable the upstream updater; updates are downloaded from this fork's Releases page. No Sparkle feed is published for these builds.

The workflow only needs its repository GITHUB_TOKEN with contents write permission. A merge containing upstream workflow changes may be rejected by GitHub's token restrictions; the run fails safely and such a merge must be pushed using an account with workflow permission. Failure notifications follow your GitHub Actions notification settings.
