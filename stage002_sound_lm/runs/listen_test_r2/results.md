### musicgen-small, singing: **FAIL**

60 clips from 20 performers.

| Condition | Bits per second of hidden target |
|---|---|
| 1. Last 1 s only | 1021.2 |
| 2. Last 10 s | 1016.9 |
| 3. Earlier 9 s shuffled | 1020.2 |
| 4. Earlier 9 s from another recording | 1023.8 |
| 5. Earlier 9 s rotated (diagnostic) | 1019.9 |
| Unigram on 10 s (no model) | 1659.4 |
| Bigram on 10 s (no model) | 1729.6 |

- **10 s vs 1 s: +0.4% (95% CI -0.1 to +0.9)**
- 10 s vs strongest simple baseline (model, last 1 s only (c1)): +0.4% (95% CI -0.1 to +0.9)
- 10 s vs shuffled: +0.3% (95% CI +0.2 to +0.5)
- 10 s vs swapped: +0.7% (95% CI +0.4 to +0.9)
- 10 s vs rotated (diagnostic, not in verdict): +0.3% (95% CI +0.2 to +0.4)
- 10 s vs 1 s, by part of the target: 0.0-0.5s: +1.2% (95% CI +0.4 to +2.0); 0.5-1.0s: +0.6% (95% CI -0.4 to +1.5); 1.0-2.0s: -0.0% (95% CI -0.6 to +0.6)

### musicgen-small, speech: **FAIL**

111 clips from 37 performers.

| Condition | Bits per second of hidden target |
|---|---|
| 1. Last 1 s only | 1350.2 |
| 2. Last 10 s | 1318.9 |
| 3. Earlier 9 s shuffled | 1321.0 |
| 4. Earlier 9 s from another recording | 1331.1 |
| 5. Earlier 9 s rotated (diagnostic) | 1319.8 |
| Unigram on 10 s (no model) | 1773.5 |
| Bigram on 10 s (no model) | 1829.0 |

- **10 s vs 1 s: +2.3% (95% CI +2.1 to +2.6)**
- 10 s vs strongest simple baseline (model, last 1 s only (c1)): +2.3% (95% CI +2.1 to +2.6)
- 10 s vs shuffled: +0.2% (95% CI +0.1 to +0.2)
- 10 s vs swapped: +0.9% (95% CI +0.7 to +1.2)
- 10 s vs rotated (diagnostic, not in verdict): +0.1% (95% CI +0.0 to +0.1)
- 10 s vs 1 s, by part of the target: 0.0-0.5s: +3.3% (95% CI +2.9 to +3.7); 0.5-1.0s: +2.6% (95% CI +2.2 to +3.0); 1.0-2.0s: +1.7% (95% CI +1.3 to +2.0)

### slam-scaled, singing: **PASS**

60 clips from 20 performers.

| Condition | Bits per second of hidden target |
|---|---|
| 1. Last 1 s only | 46.9 |
| 2. Last 10 s | 42.9 |
| 3. Earlier 9 s shuffled | 43.8 |
| 4. Earlier 9 s from another recording | 43.9 |
| 5. Earlier 9 s rotated (diagnostic) | 43.5 |
| Unigram on 10 s (no model) | 96.9 |
| Bigram on 10 s (no model) | 97.8 |

- **10 s vs 1 s: +8.7% (95% CI +6.6 to +10.8)**
- 10 s vs strongest simple baseline (model, last 1 s only (c1)): +8.7% (95% CI +6.6 to +10.8)
- 10 s vs shuffled: +2.2% (95% CI +0.9 to +3.5)
- 10 s vs swapped: +2.3% (95% CI +0.1 to +4.5)
- 10 s vs rotated (diagnostic, not in verdict): +1.6% (95% CI +0.1 to +3.1)
- 10 s vs 1 s, by part of the target: 0.0-0.5s: +11.7% (95% CI +7.9 to +15.7); 0.5-1.0s: +9.9% (95% CI +5.7 to +13.9); 1.0-2.0s: +5.8% (95% CI +2.8 to +9.0)

### slam-scaled, speech: **PASS**

111 clips from 37 performers.

| Condition | Bits per second of hidden target |
|---|---|
| 1. Last 1 s only | 59.1 |
| 2. Last 10 s | 53.5 |
| 3. Earlier 9 s shuffled | 54.6 |
| 4. Earlier 9 s from another recording | 60.1 |
| 5. Earlier 9 s rotated (diagnostic) | 54.7 |
| Unigram on 10 s (no model) | 170.8 |
| Bigram on 10 s (no model) | 170.4 |

- **10 s vs 1 s: +9.6% (95% CI +7.8 to +11.3)**
- 10 s vs strongest simple baseline (model, last 1 s only (c1)): +9.6% (95% CI +7.8 to +11.3)
- 10 s vs shuffled: +2.0% (95% CI +0.7 to +3.3)
- 10 s vs swapped: +11.0% (95% CI +9.4 to +12.7)
- 10 s vs rotated (diagnostic, not in verdict): +2.2% (95% CI +1.2 to +3.2)
- 10 s vs 1 s, by part of the target: 0.0-0.5s: +10.6% (95% CI +8.0 to +13.2); 0.5-1.0s: +11.8% (95% CI +8.3 to +15.6); 1.0-2.0s: +7.9% (95% CI +4.9 to +10.8)


## Clips

**speech**: 111 clips kept of 111, from 37 performers.
- Excluded: none
- Swap source: {'other chapter': 78, 'same chapter/song, other recording': 33}
- Swap pitch gap (rough): median 1.1 semitones, 46% within 1 semitone
- Swap tempo gap (rough onset rate): median 8%

**singing**: 60 clips kept of 60, from 20 performers.
- Excluded: none
- Swap source: {'other song, other style': 10, 'other song, same style': 50}
- Swap pitch gap (rough): median 2.5 semitones, 13% within 1 semitone
- Swap tempo gap (rough onset rate): median 28%
