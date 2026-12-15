# Why the exam grader works the way it does

Each rule in the [exam grader](../workflows/exam-grader.md) workflow rests on a finding below. Sources were read on their own pages in December 2026.

| Rule | Finding |
| --- | --- |
| Use past exams as practice tests | Practice testing and distributed practice were the only two "high utility" techniques in a review of ten study methods; rereading and summarizing were rated low (Dunlosky et al., 2013). Restudying won at 5 minutes, but testing won at 2 days and 1 week, and restudy inflated confidence (Roediger & Karpicke, 2006). |
| No help during the attempt | High-school students with unguarded GPT-4 access did better on practice and 17% worse on the later exam; a version that gave hints, not answers, largely removed the harm (Bastani et al., 2025). Trying problems before instruction beats instruction first, g = 0.36 (Sinha & Kapur, 2021). |
| Grade after a break | Delayed feedback led to better retention than immediate feedback (Butler, Karpicke & Roediger, 2007). |
| Record confidence; review confident errors and unsure successes first | High-confidence errors are corrected more readily than low-confidence ones (Butterfield & Metcalfe, 2006). Feedback roughly doubled later retention of correct answers given with low confidence (Butler, Karpicke & Roediger, 2008). |
| Give graders the official solution and a marking scheme; three graders | With a strong reasoning model, reference solutions, marking schemes and simple ensembling, proof-grading error fell to 0.93 points on a 0 to 7 scale (Ma et al., 2025). Unaided models scored at most 30% on USAMO 2025 proofs, so a model's own solution is not a safe key (Petrov et al., 2025). |
| Fresh contexts; no self-checking | Without outside feedback, LLMs rarely correct their own reasoning and sometimes make it worse (Huang et al., 2024). |
| Blind the grader to confidence and commentary | A student's suggested answer shifted LLM grading accuracy by up to 15 points (Arvin, 2025). LLM judges also favour longer answers and their own outputs (Zheng et al., 2023). |
| One problem per call; confirm transcription; rule on diagrams and failing work | On a handwritten exam, reading the handwriting was the hardest step, a whole-exam rubric caused bookkeeping errors, diagrams were graded less reliably, and failing work still needed a human (Kortemeyer, Nöhl & Onishchuk, 2024). |
| Track grader against your rulings | Leniency, strictness and self-preference in automatic graders can be measured from their disagreements with human grades (Dubois et al., 2025). |
| Changed problems, spaced and mixed | The best spacing gap was about 20 to 40% of a one-week retention interval and 5 to 10% of a one-year interval (Cepeda et al., 2008). Mixed practice beat blocked practice, 72% vs 38%, on a test two weeks later (Rohrer, Dedrick & Burgess, 2014). |
| Explain the corrected solution yourself | Self-explanation had a mean effect of g = 0.55 over 64 studies (Bisra et al., 2018). |

## Sources

- Arvin (2025), "Check My Work?", arXiv:2506.10297.
- Bastani et al. (2025), PNAS 122(26), e2422633122.
- Bisra, Liu, Nesbit, Salimi & Winne (2018), Educational Psychology Review.
- Butler, Karpicke & Roediger (2007), Journal of Experimental Psychology: Applied 13(4), 273–281.
- Butler, Karpicke & Roediger (2008), JEP: Learning, Memory, and Cognition 34(4), 918–928.
- Butterfield & Metcalfe (2006), Metacognition and Learning 1, 69–84.
- Cepeda, Vul, Rohrer, Wixted & Pashler (2008), Psychological Science 19(11), 1095–1102.
- Dubois et al. (2025), "Skewed Score", arXiv:2507.03772.
- Dunlosky, Rawson, Marsh, Nathan & Willingham (2013), Psychological Science in the Public Interest 14(1), 4–58.
- Huang et al. (2024), "Large Language Models Cannot Self-Correct Reasoning Yet", ICLR 2024, arXiv:2310.01798.
- Kortemeyer, Nöhl & Onishchuk (2024), arXiv:2406.17859.
- Ma et al. (2025), "Reliable Fine-Grained Evaluation of Natural Language Math Proofs", NeurIPS 2025, arXiv:2510.13888.
- Petrov et al. (2025), "Proof or Bluff", arXiv:2503.21934.
- Roediger & Karpicke (2006), Psychological Science 17(3), 249–255.
- Rohrer, Dedrick & Burgess (2014), Psychonomic Bulletin & Review 21(5), 1323–1330.
- Sinha & Kapur (2021), Review of Educational Research 91(5), 761–798.
- Zheng et al. (2023), "Judging LLM-as-a-Judge with MT-Bench and Chatbot Arena", NeurIPS 2023, arXiv:2306.05685.
