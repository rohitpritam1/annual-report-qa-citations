# Held-out citation audit (looser check)

Answers that were correct but failed the strict citation check. 'Number in cited passages' asks only
whether each figure appears somewhere in a passage the model cited. It is a diagnostic. The headline
scores use the strict check.

| System | Question | Cited | Number in cited passages |
|---|---|---|---|
| tuned | H09 | MSFT-0100, MSFT-0154 | yes |
| tuned | H16 | NKE-0118 | yes |
| tuned | H20 | NKE-0121, NKE-0214 | yes |
| tuned | H22 | AAPL-0104, MSFT-0203 | yes |
| plain | H03 | AAPL-0116 | yes |
| plain | H04 | AAPL-0129 | yes |
| plain | H08 | MSFT-0103, MSFT-0203 | yes |
| plain | H09 | MSFT-0154, MSFT-0112 | yes |
| plain | H16 | NKE-0118 | yes |
| plain | H17 | NKE-0128 | yes |
| plain | H20 | NKE-0121 | yes |

- tuned: 4 correct answers failed the strict citation check, 4 of them cite a passage that holds the number.
- plain: 7 correct answers failed the strict citation check, 7 of them cite a passage that holds the number.
