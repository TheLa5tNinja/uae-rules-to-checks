# Key commitment

The answer key is kept out of this repository so the system can never see it. Its SHA-256 is published
here **before** any prediction is made, so anyone can later check the key was not changed after the
results were known.

| Date locked | Key SHA-256 | English labelled by | Arabic labels |
|---|---|---|---|
| 2026-12-10 | 3f1c3288be2854e95f09d7b2c15a983d77af6b35506e6149efc9ed65a6dced90 | AI draft, accepted by Sul without independent labelling | AI draft, not reviewed by an Arabic reader (exploratory) |

**Verification result (2026-12-10): does not match.** The key file used for scoring has SHA-256
`4443986580331609205d378d7127285eda66025a65ec174231149255c2788c0c`, not the value above, so this commitment
does not verify it. The scored labels are identical to the AI draft key supplied with the test pack before
any prediction was made (draft SHA-256 `763480168aaab2ef938f60a845db629fe5c033f29be6e04c100f614edc2f4266`).
A future run should hash the exact file that is later used for scoring and not re-save it afterwards.
