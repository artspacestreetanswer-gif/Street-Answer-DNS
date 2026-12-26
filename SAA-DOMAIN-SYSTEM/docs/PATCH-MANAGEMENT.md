# Patch management

The initial repository has no previous source tree, so `patches/0001-initial-release.patch` records the baseline and explains why no fabricated diff is supplied. For future changes, create patches from the previous release commit using `git diff --binary PREVIOUS..NEW > patches/NNNN-topic.patch`; verify with `git apply --check` and reverse with `git apply -R`. Update ROADMAP and CHANGELOG in every implementation commit.
