# O1 freeze record (corrected 2027-01-02)

## Correction of the original freeze pointer

The originally published FREEZE.md recorded a **local git commit**
`83c4864aafba7aebfab255751b51e9fc26a33d82` as the "O1 freeze commit". That
commit existed only in an unpublished local git history; the public repo was
populated through the GitHub web editor, which produced a different commit
sequence. A pointer into a history that does not exist publicly is not freeze
evidence. That pointer is hereby **retired**.

## Corrected freeze statement

- **Freeze tree**: `main` @ `597f78caffcee58849a2d9fbf9f85ed042542f74`
  (2027-01-01T09:42:46Z) — the first public state containing the complete O1
  pack (14 files, byte-verified via the GitHub contents API).
- **Immutable anchor**: tag `o1-freeze` on the commit that introduces this
  corrected FREEZE.md. Every pack file in that commit is byte-identical to the
  freeze tree above; FREEZE.md is the only changed file.
- Amendment policy: any later change is an append-only amendment with explicit
  rationale; silent edits of frozen expectations are forbidden (task book
  §3.3).

## Per-file sha256 at the freeze tree

| file | sha256 |
|---|---|
| INPUT_MANIFEST.json | `f3b068ca4c393da1db2b5a556a321083b5ed8fc796aa574abdd78724c0f4087a` |
| CONTAMINATION.md | `d534abaccb9be912863a72ad4f9d824e682cd2bc85cc513365722aafe6203a68` |
| README.md | `6259786c450178b2281e2e0ee21106f2202fe42be2834be2c797e30983c527d0` |
| FREEZE.md | `6da0a92600d7f91ed307fa03b2cb9478be15c4c4b80e4905ca413bffef16c459` |
| inputs/SPEC.md | `cc775ef011c2f9450bde10693aa5bee69c8ab31b0b5e10df69751c1125091f7a` |
| inputs/vectors.json | `e4629091b483135f6cb2ee28c19c127fde7ef43d3ad3904e70a5a1f9a56c9877` |
| semantics/SEMANTIC_CHECKLIST.md | `08a9f7bdaebd7b75d544f7bb439fe28b5905eea93532a2ec12a6198c28a683d7` |
| semantics/expected_cases.json | `5d38f08cb7cd900b89519dbc4056995a70e4ceac91d5fd8b1316195a2ab5f42e` |
| semantics/make_cases.py | `e30365088580fce8e04fca8e9bfd71a4a903a24981c7dad085de611dcc6f5eed` |
| semantics/check_cases.py | `a7bffbb97eb9eb5ac784e74860af7eebb0d30fef15b34e3f6e26ceb2e96291bb` |
| semantics/o1_selfcheck.json | `c249833960940944c39ed5f935aa78cf4d4ce94b119a839e1ddfd69a6fef4f54` |
| audit/README.md | `92c1044711adb7e62f75f7d9aebc963501029cbaf5130fd0f504e261c6490fd5` |
| migration-row-2026-0222/README.md | `ce17799ca52cb6892521b1800b2ae4ded0bad71ca906d1223bda2d1834f863e1` |
| external-trial/README.md | `4b008fbcbdc4926f58b9e7413ef1936c3c9a75d85a430caf634a5d34545b152c` |

## Independent verification

```bash
git clone https://github.com/oliver6661818/cangzeng-kernel-v0-migration-audit
cd cangzeng-kernel-v0-migration-audit && git checkout o1-freeze
sha256sum inputs/SPEC.md inputs/vectors.json
# expect: cc775ef011c2f9450bde10693aa5bee69c8ab31b0b5e10df69751c1125091f7a
#         e4629091b483135f6cb2ee28c19c127fde7ef43d3ad3904e70a5a1f9a56c9877
python3 semantics/check_cases.py semantics/expected_cases.json --out /tmp/o1_selfcheck.json
# expect: 32 cases, mismatches = 0
```

## Tag status (updated 2027-01-02)

Tag `o1-freeze` EXISTS: `refs/tags/o1-freeze` -> `f5997a2f16bbb78200baeb860656f4aa6a2c9549`.
That tree contains the complete frozen O1 pack (all 14 freeze files byte-identical
to the freeze tree `597f78caf...`), the corrected FREEZE.md, and the O3/O4
deliverables added afterwards. The original plan was to tag exactly
`a12786d8289f78b288bde867ba6574e79c3dca8d` (the commit that introduces the
corrected FREEZE.md); the release UI pinned the tag to the repository HEAD at
publish time instead. The difference is only the files added AFTER the freeze
(O3/O4 deliverables) — the 14 frozen O1 files are identical in both trees.
Re-tagging to `a12786d8289f...` was attempted (delete + recreate) and abandoned
as the evidence value is identical; the authoritative anchors remain:
`597f78caf...` (freeze tree) and `a12786d8289f...` (corrected declaration).
