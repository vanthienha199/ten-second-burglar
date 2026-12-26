# Making a release

1. Raise `VERSION` in `burglar.py` and add it to `CHANGELOG.md`.
2. `python3 scripts/build.py` and `/usr/bin/python3 -m unittest` and `/usr/bin/python3 scripts/break_out.py`
3. Commit, push, and wait for the tests on GitHub.
4. Make signed checksums with your own SSH key, one that has a passphrase:

   ```bash
   shasum -a 256 burglar.py ten-second-burglar > SHA256SUMS
   ssh-keygen -Y sign -f KEYFILE -n file SHA256SUMS
   ```

5. `gh release create vVERSION burglar.py ten-second-burglar SHA256SUMS SHA256SUMS.sig --title "ten-second-burglar VERSION"`
6. The description of the repository says "macOS only", for example: *See what one bad package could take from your laptop. Counts only, no network, no writes. macOS only.*
7. Clone it fresh and run the line from the README.
