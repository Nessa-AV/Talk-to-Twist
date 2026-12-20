// Aligns the expected words with the recognized words (edit-distance alignment)
// so the UI can show a word-by-word comparison.

export type WordStatus = "match" | "substituted" | "missing" | "extra";

export interface AlignedWord {
  status: WordStatus;
  expected?: string;
  recognized?: string;
}

export function alignWords(expected: string[], recognized: string[]): AlignedWord[] {
  const n = expected.length;
  const m = recognized.length;

  // dp[i][j] = fewest edits to turn the first i expected words into the first j recognized words
  const dp: number[][] = Array.from({ length: n + 1 }, () => new Array<number>(m + 1).fill(0));
  for (let i = 0; i <= n; i++) dp[i][0] = i;
  for (let j = 0; j <= m; j++) dp[0][j] = j;

  for (let i = 1; i <= n; i++) {
    for (let j = 1; j <= m; j++) {
      const cost = expected[i - 1] === recognized[j - 1] ? 0 : 1;
      dp[i][j] = Math.min(dp[i - 1][j - 1] + cost, dp[i - 1][j] + 1, dp[i][j - 1] + 1);
    }
  }

  // Walk back from the end to recover which edit happened at each step.
  const result: AlignedWord[] = [];
  let i = n;
  let j = m;
  while (i > 0 || j > 0) {
    if (i > 0 && j > 0) {
      const same = expected[i - 1] === recognized[j - 1];
      if (dp[i][j] === dp[i - 1][j - 1] + (same ? 0 : 1)) {
        result.push({
          status: same ? "match" : "substituted",
          expected: expected[i - 1],
          recognized: recognized[j - 1],
        });
        i--;
        j--;
        continue;
      }
    }
    if (i > 0 && dp[i][j] === dp[i - 1][j] + 1) {
      result.push({ status: "missing", expected: expected[i - 1] });
      i--;
    } else {
      result.push({ status: "extra", recognized: recognized[j - 1] });
      j--;
    }
  }
  return result.reverse();
}