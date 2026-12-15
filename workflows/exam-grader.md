# Exam grader

Use this workflow to practise with a past or practice exam: sit it cold, have fresh LLM graders mark it against the official solution without seeing how sure you were, settle any doubtful grade yourself, and turn each miss into a spaced, changed re-attempt. It works in the target project (a course or study folder), and every output stays there. `<agentic-workflows>` below means the path to this repository's checkout.

Do not use it on graded work, a live assessment, or material whose course policy forbids AI help. Hand those back to the student. For learning a topic for the first time, use a teaching workflow first; an exam is a test of what has been studied, not a first exposure. The reasons behind each rule are in [the evidence note](../references/exam-grading-evidence.md).

Conventions used below:

| Name | Meaning |
| --- | --- |
| `EXAM` | One attempt's directory, `exams/<course>/<exam-id>/` in the target project, unless the project already has a place for exams. |
| `LOG` | The error log shared by all exams, `exams/errors.csv`, copied once from [the error log template](../templates/error-log.csv). |
| `exams` | `python3 <agentic-workflows>/scripts/exams.py`, run from the target project's root. Standard library only; `exams --help` lists the files and columns. |
| `P` | A problem id such as `P1` or `P3b`, the same in every file name and CSV row. |
| Grader | A fresh agent context that sees only one packet from `exams packet`. Never the session that helped during the attempt. |

## 1. Set up

**Inputs.** The student's request. The target project's instructions and the course's AI policy. The exam paper and its solutions, if any.

**Do.**

1. Check that this exam is practice material and that the student has studied its topics at least once. If either is unclear, ask.
2. Create `EXAM` with `problems/`, `key/`, `answers/` and `attempt/`. Copy [the meta template](../templates/exam-meta.csv) to `EXAM/meta.csv` and [the grades template](../templates/exam-grades.csv) to `EXAM/grades.csv`. Copy the error log template to `LOG` if it does not exist.
3. Write each problem statement to `EXAM/problems/P.md` and list each problem with its points in `meta.csv`, leaving `confidence` and `minutes` empty.
4. Move the official solutions into `EXAM/key/` without showing them. If there are none, write "no official key" in `EXAM/key/README.md`; stage 4 builds one.
5. Write down the real exam's conditions in `EXAM/README.md`: time limit, allowed notes or formula sheet, calculator rules.

**Output.** `EXAM/` with `meta.csv`, `grades.csv`, `problems/`, `key/` and `README.md`.

**Advance when** `exams status EXAM` lists every problem with `statement=yes`, and the student has not seen anything under `key/`.

## 2. Attempt

**Inputs.** `EXAM/problems/`, the conditions in `EXAM/README.md`.

**Do.**

1. The student sits the exam timed and closed-book under the real conditions, writing in `EXAM/attempt/` (Typst or scans) or on a whiteboard.
2. Give no hint, check, or solution during the attempt, even if asked. If the student asks for help, say that the attempt pauses and help ends it; record which problems were attempted with help.
3. Before moving to the next problem, the student writes a confidence from 0 to 100 and the minutes spent in `meta.csv`. Confidence is the chance that the answer earns full credit.
4. Mark a problem left blank with confidence 0.

**Output.** The attempt files and a filled `meta.csv`.

**Advance when** `exams status EXAM` shows `attempt=yes` for every problem.

## 3. Transcribe

**Inputs.** `EXAM/attempt/` and any whiteboard log or scans.

**Do.**

1. For each problem, write the student's answer as text in `EXAM/answers/P.md`: their steps and final result in their own order, with nothing corrected, completed, or tidied. Describe a diagram in words and mark the problem as diagram-dependent.
2. Leave out anything about confidence or feelings ("I think", "not sure"). Those stay in `meta.csv`.
3. Show the student each transcription. They correct it until it says what they wrote, then add a line `confirmed: yes`.

**Output.** `EXAM/answers/P.md` for every problem, each confirmed.

**Advance when** `exams status EXAM` shows `confirmed=yes` for every problem.

## 4. Grade

**Inputs.** `EXAM/problems/`, `EXAM/key/`, `EXAM/answers/`. Start this stage after a break, ideally the next day, unless the student asks for it sooner.

**Do.**

1. Before opening any answer, make sure each `key/P.md` has a marking scheme with points per item. Write one from the official solution if it has none.
2. If there is no official key, write a reference solution per problem, then have a separate fresh context try to find a hole in it (the math-olympiad or proof-audit skill, where installed). Start each such file with the line `Unofficial key`. If a hole is found and not fixed, the problem is graded by the student alone.
3. For each problem, build the packet with `exams packet EXAM P --out EXAM/packets/P.md`. It refuses an unconfirmed answer or one that tells the grader how sure the student was.
4. Give each packet to three graders, each a fresh context that sees only that packet. One problem per grader call; never a whole exam at once.
5. Copy each grader's `RESULT:` line into `grades.csv` as one row: problem, grader (`g1`, `g2`, `g3`), score, verdict, location. Keep each full grader reply in `EXAM/grades/P-gN.md`.
6. Run `exams tally EXAM`. For each flagged problem, show the student the graders' quoted lines and the key, and record their decision as a row with grader `me`. Diagram-dependent problems always get a `me` row.

**Output.** `EXAM/grades.csv`, `EXAM/grades/`, and the tally.

**Advance when** `exams tally EXAM` exits 0 and prints `tally complete`.

## 5. Review

**Inputs.** The tally's review order, the graders' replies, the key.

**Do.**

1. Go through problems in the tally's review order: confident but wrong first, then right but unsure, then the other lost points.
2. For each, the student first says what they think went wrong, then reads the key and the grader replies.
3. Write one `LOG` row per lesson: the student's model, the real model, the signal they missed, the root concept, and a prevention. Classify it as `slip`, `pattern`, `concept`, `knowledge` or `process`. A right-but-unsure problem gets a row only if the student could not explain why the answer is right.
4. The student explains the corrected solution in their own words. Check the explanation against the key and point out gaps with questions, not answers.

**Output.** New rows in `LOG`.

**Advance when** every problem in the review order has a `LOG` row or a one-line reason in `EXAM/README.md` why it teaches nothing new.

## 6. Schedule

**Inputs.** The new `LOG` rows, the date of the real exam if known.

**Do.**

1. For each `concept` or `knowledge` row, write a changed version of the problem (new numbers, a new setting, or the reverse question) in the `card` column. Never reuse the original wording.
2. Set `next_revisit`. With a real exam ahead, use about a fifth to a third of the days left, at least one day; otherwise one week.
3. On a revisit, the student attempts the card cold, mixed with due cards from other courses (`exams errors LOG --due <date>`). If it goes well, push `next_revisit` further out or set `status` to `retired`; if not, add a row.
4. After three or more exams in a course, run `exams calibration EXAM...` and tell the student where their stated confidence and their full-credit rate differ by more than about 15 points.
5. If the student keeps flashcards elsewhere, give them the cards to import. Do not write to their flashcard app unless they ask.

**Output.** `LOG` with cards and revisit dates; a calibration note in `EXAM/README.md` when run.

**Advance when** `exams errors LOG` exits 0.

## 7. Checkpoint

**Inputs.** The target project's working tree.

**Do.** Follow the [repository checkpoint](repository-checkpoint.md) workflow in the target project. Exam papers and official solutions often belong to the course: keep them out of any public repository.

**Output.** A checkpoint report listing the files ready to commit and the checks run.

**Advance when** the user explicitly approves a commit or push. Without that approval, stop here and leave the files uncommitted.
