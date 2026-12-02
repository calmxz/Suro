# How published tutoring systems arrange their AI jobs

This file answers [issue 28](https://github.com/calmxz/Suro/issues/28). The question: how do published tutoring systems that use language models arrange their AI jobs, and which arrangements have evidence behind them?

It covers these parts of the question:

- A claim-by-claim check of the NotebookLM summary in the first comment of the issue.
- The five systems that the summary names: IntelliCode, ITAS, HPO, PETITE, and MultiTutor.
- Other systems from 2023 to 2026, and studies that compare a design with several model roles to a single-prompt tutor.
- The cost of each design in model calls, where a paper states it.
- What fits Suro's limits and what does not.

The file reports findings and options. It does not choose Suro's arrangement of jobs. The owner makes that decision.

It does not repeat the earlier research in `docs/research/tutoring-and-gap-finding.md` on the branch `research/tutoring-and-gap-finding`. That file covers trials of AI tutors, TutorBench, and LearnLM.

## Short answer

- All five named papers exist. Only two of them describe a tutor built for people: ITAS and IntelliCode. Five people used ITAS. IntelliCode was tested only with simulated tutees.
- HPO does not judge a tutee's answer. It classifies a tutor's reply on a benchmark. PETITE is not a tutor. It is a method for code generation in which one model reviews the code of another.
- None of the five papers measures what a person learned. ITAS states this plainly. IntelliCode states that its simulations cannot replace human studies.
- No paper that I opened tests a design with several model roles against a single-prompt tutor with human tutees and a learning measure.
- Ruffle&Riley comes closest. Its two-agent tutor showed no significant learning gain over scripted question chatbots or over reading.
- The closest comparisons use expert ratings, benchmarks, or simulated tutees. In those, a design that fixes the teaching decision in plain code beat a single prompt on rule keeping.
- One design (ES-LLMs) states one model call for each tutor reply. Plain code makes every decision, and the model only writes the words.
- Where a paper states cost, more model calls cost more. ITAS makes four model calls for each chat question. HPO takes about ten times as long as one call.
- The summary's three "success factors" are design claims. No paper that I opened tests one of them against a learning measure.
- The summary's claim that separation "eliminates" sycophancy has no support. HPO, the paper behind it, says "mitigates" and reports a benchmark score.

## How to read the labels

Each system has one evidence class.

- **Learning result**: the paper measures what people learned, with a comparison group.
- **Comparison with a single prompt**: the paper compares the design with a single-prompt baseline, but not on what people learned.
- **System metric only**: the paper reports numbers about the system, such as volume, latency, benchmark scores, or simulated results. It has no single-prompt baseline and no learning measure.
- **Design description only**: the paper describes the design and gives no measurement of it.

A note on terms. The papers use "student", "lesson", "session", "step", "topic", "concept", "mastery", "gap", and "quiz" in their own meanings. This file marks those uses as the paper's terms. Without a qualifier, a glossary word has its Suro glossary meaning.

This file calls the people in studies "tutees" or "participants". A "simulated tutee" is a program or a model that plays that part. "Learner" means an adult who uses Suro.

The words reader, splitter, tutor, judge, gap finder, source finder and checker, and note writer are Suro's working names for its AI jobs. They are not glossary terms. This file uses them only in the section on Suro.

"Opened in full" means that I read the body of the paper. "Abstract only" means that I read only the abstract page.

## 1. Check of the NotebookLM summary

### 1.1 The five names

| Name | Found | What the paper is | Who or what is judged |
|------|-------|-------------------|------------------------|
| IntelliCode | Yes | A tutor for programming problems, with six roles and one stored record of the tutee | The tutee's code, with tests and a model review |
| ITAS | Yes | A tutor for a graduate quantum computing course, used by five people for one semester | The tutee's code at a checkpoint, by a model call |
| HPO | Yes | A classifier for the quality of a tutor's reply, tested on a benchmark | A candidate tutor reply. No tutee takes part. |
| PETITE | Yes | A method for code generation with two model roles | Code that a model wrote. No person takes part. |
| MultiTutor | Yes | A system that answers a question with a long, researched reply and animations | Nothing. The paper describes no check of an answer. |

The summary treats the five as one family with a shared blueprint. They are not one family. Two of the five are not tutoring systems for people.

The summary also draws on a sixth paper that it does not list: the "Personalized Curriculum Builder". Section 2.6 covers it.

### 1.2 Claim by claim

| Claim in the summary | Result | Where I checked |
|----------------------|--------|-----------------|
| IntelliCode has a StateGraph Orchestrator that is the only writer of the stored record | Holds | IntelliCode, section 2.1 |
| Agents propose changes, and the orchestrator validates them and commits them as one update | Holds for IntelliCode only | IntelliCode, section 2.1 |
| The Learner Profiler in IntelliCode updates Bayesian Knowledge Tracing parameters | Does not hold as stated. The paper says "BKT-inspired". The update rule is a hand-made formula, and the Profiler runs as plain code. | IntelliCode, sections 3 and 3.1, appendix C.2 |
| IntelliCode has a 5-level hint ladder: metacognitive, conceptual, strategic, structural, targeted | Holds | IntelliCode, section 3.1, "Pedagogical Feedback" |
| IntelliCode has a Skill Assessment Agent that judges a submission | Holds. It runs test cases and adds a model review of the code. | IntelliCode, section 3.1 |
| The Content Curator in IntelliCode applies a rule of 40% due reviews, 50% growth zone, and 10% challenge | Holds. The Curator runs as plain code. | IntelliCode, section 3.1 and equation 1 |
| The Progress Synthesizer in IntelliCode uses an enhanced SM-2 schedule | Holds | IntelliCode, section 3.1, appendix C.4 |
| The Engagement Orchestrator in IntelliCode reports trends to a human instructor | Does not hold. It sends prompts to the tutee. The instructor report is in ITAS. | IntelliCode, section 3.1; ITAS, section VII |
| ITAS has parallel video, code, and guidance agents | Holds | ITAS, section V-B |
| ITAS has a "Synthesizer / Governor" that enforces a single-writer rule | Does not hold. The Synthesizer merges three reports into one reply. The words "governor" and "single-writer" are not in the paper. | ITAS, section V-D, and a word search of the paper |
| The ITAS Autograder checks both the result and the method | Holds. It is one model call that returns a boolean and a reason. It does not run tests. | ITAS, section V-E and listing 2 |
| The ITAS analytics agent addresses the "Blind Instructor Problem" | Holds | ITAS, section VII-A |
| ITAS agents return Pydantic-validated data | Holds. The authors cut the schemas to three or four fields to stop filler. | ITAS, section V-B and listing 1 |
| HPO has Conceptual, Behavioral, and Trajectory Analysts that write a "pedagogical briefing" | Holds, but they brief a classifier of tutor replies, not a tutor | HPO, section 2.2 and appendix A |
| HPO has three critics: permissive, strict, and a devil's advocate | Partly holds. HPO has two critics and a Devil's Advocate that questions both. Three more roles follow: a Judge, a Stress Analyst, and a Lead Evaluator. | HPO, sections 2.3 and 2.4 |
| HPO judges a "student submission" on a conceptual task | Does not hold. The input is a dialogue and a candidate tutor reply. The output is two labels for the tutor reply. | HPO, section 2.1 |
| PETITE has a "Tutor Judge" | Does not hold as named. The word "judge" is not in the paper. A tutor agent reviews code from a student agent. Both are the same model. | PETITE, abstract and section III; a word search of the paper |
| PETITE stops early when the tutor finds the answer correct | Holds. The loop stops when the tutor's text contains a fixed phrase. | PETITE, section III-C |
| MultiTutor has a Visual Learning Agent that makes Manim animations, and a Scaffolding Agent | Holds | MultiTutor, section 2.1 |
| The teaching agents give Socratic hints and hold back the solution | Holds for ITAS and IntelliCode. Does not hold for MultiTutor. The words "Socratic" and "hint" are not in that paper. | ITAS, sections V-B and V-D; IntelliCode, section 3.1; a word search of MultiTutor |
| A "LangGraph Runtime" in the Personalized Curriculum Builder | Holds. The paper is in a different journal from the other five. | Section 2.6 of this file |
| After a failure, the planner injects "prerequisite remedial sub-graphs" | Holds for the Personalized Curriculum Builder only | Section 2.6 of this file |
| A "Synthesizer / Governor" in "maritime architectures" | No paper found | One web search |
| Separation of generation from evaluation "eliminates sycophancy" | Not supported. HPO says that it "mitigates" a failure, and its evidence is a benchmark F1 score. | HPO, sections 3.2 and 4 |
| The systems are "successful" or "high-performing" | Not supported for learning. No paper of the five measures what a person learned. | Sections 2.1 to 2.5 of this file |
| Structured schemas keep latency and token use low | Not tested in any paper of the five. ITAS reports only that shorter schemas reduced filler. | ITAS, section V-B |

### 1.3 Where the summary merged systems

- The "six roles" list is close to IntelliCode's own table of six agents. The summary then filled each role with examples from other papers.
- The "independent evaluator" role merges three different jobs. Two papers judge a tutee's work. HPO judges a tutor's reply. PETITE has a model that reviews a model.
- The "five steps" merge IntelliCode's commit rule, ITAS's parallel agents, HPO's debate, and the back-routing of the Personalized Curriculum Builder. No single paper has all five.
- "Engagement monitor and human-in-the-loop" merges IntelliCode's prompts to the tutee with ITAS's report to the instructor.

## 2. The systems that the summary names

### 2.1 IntelliCode

**Paper.** Jones David and Shreya Ghosh, "IntelliCode: A Multi-Agent LLM Tutoring System with Centralized Learner Modeling". EACL 2026 System Demonstrations, pages 129-138. [ACL Anthology](https://aclanthology.org/2026.eacl-demo.10/), [arXiv 2512.18669](https://arxiv.org/abs/2512.18669). Opened in full (arXiv version 1).

**Evidence class: system metric only.** The paper has no study with people.

**What it teaches.** Data structures and algorithms problems. A tutee writes code, and tests can check it.

**Roles** (table 1 and section 3.1 of the paper):

| Role | Reads | Writes | Model or plain code |
|------|-------|--------|---------------------|
| StateGraph Orchestrator | An event, and the outputs of the agents | The stored record. It is the only writer. | Built on LangGraph. The paper does not say whether a model takes part. |
| Skill Assessment | The submitted code | Test results, and suggestions on a passing solution | Test execution, plus a model for the code review |
| Learner Profiler | Correctness, tags, error patterns, time, hint use, the paper's "mastery map" | Changes to the paper's "mastery" numbers, misconceptions, trends | Plain code (section 3.1) |
| Pedagogical Feedback | The tutee's proficiency estimate and hint history | One hint at one of five levels | Model |
| Content Curator | The paper's "mastery" numbers and the dependency graph | The next problems, by the 40/50/10 rule | Plain code (section 3.1) |
| Progress Synthesizer | Recall quality and history | Review dates, by an SM-2 variant | A formula (appendix C.4). The paper does not say whether a model takes part. |
| Engagement Orchestrator | Streaks, inactivity, failure streaks | Rate-limited prompts to the tutee | Not stated |

**Where plain code does the work.** The orchestrator routes five event types to fixed sets of agents (section 2.2). The Profiler and the Curator are plain code. The schedule follows a formula. The paper states that models do the hints and the code analysis.

**Tutee state.** One versioned record holds a number from 0 to 1 for each of the paper's "topics", review dates, engagement data, preferences, text notes on misconceptions, and a version (appendix B.1). The record is stored in ArangoDB (the implementation paragraph after section 3.1). Agents return structured outputs. The orchestrator validates them and commits one update (section 2.1).

**Evidence.**

- Ten simulated tutee runs gave a mean gain of 5.04% in the paper's "mastery" number (section 4.1).
- Tasks where a simulated tutee asked for a hint had a success rate of 89.1%, against 52.4% overall (section 4.1). This is not a controlled comparison of hints with no hints.
- The figures in "Evaluation Protocols" are targets, not results. Examples are 90% coverage and a latency under 500 ms.
- The authors state that the simulations cannot replace human studies (section 4, "Validation with Simulated Learners").

**Cost.** Model calls for each event: not stated.

### 2.2 ITAS

**Papers.** Iizalaarab Elhaimeur and Nikos Chrisochoides, Old Dominion University, three arXiv preprints of 27 April 2026:

- "ITAS: A Multi-Agent Architecture for LLM-Based Intelligent Tutoring", [arXiv 2604.24808](https://arxiv.org/abs/2604.24808). Opened in full.
- "Latency and Cost of Multi-Agent Intelligent Tutoring at Scale", [arXiv 2604.24110](https://arxiv.org/abs/2604.24110). Opened; I read the cost and discussion sections.
- "From Prototype to Classroom: An Intelligent Tutoring System for Quantum Education", [arXiv 2604.24807](https://arxiv.org/abs/2604.24807). Opened; I read the abstract, introduction, and limits.

**Evidence class: system metric only.** Five tutees, one course, one semester, and no control group (architecture paper, section IX).

**What it teaches.** A graduate course in quantum computing, with lecture video, a code notebook, and a chat.

**Roles** (architecture paper, sections V and VII):

| Role | Reads | Writes | Model or plain code |
|------|-------|--------|---------------------|
| Video Agent | The question, the checkpoint title, the lecture transcript with timestamps | `relevant_segment`, `key_insight`, `coverage_gap` | Model |
| Code Agent | The question, the checkpoint, an error catalog, all notebook code and outputs | `diagnosis`, `correct_components`, `next_step`, `alternative_approach` | Model |
| Guidance Agent | The question, the checkpoint, an instruction template for the lesson | `conceptual_gap`, `pedagogical_approach`, `misconception_flag` | Model |
| Synthesizer | The three reports | One reply of one to four sentences, with no full solution | Model |
| Autograder | Grading instructions for the checkpoint, and the tutee's code and outputs | `passed` (boolean) and `reasoning` | Model. A code callback handles an empty submission with no model call. |
| Analytics agent | Event streams for one lesson under pseudonyms, and lesson metadata | An answer to the instructor's question | Model. Fixed queries in code collect the data first. |

The four teaching agents use one model, Gemini 2.5 Flash, with thinking off (section V-D). The paper does not state the model of the Autograder.

**Where plain code does the work.** Code injects the lesson content into each prompt (section V-F). Code runs the tutee's code in a sandbox (section VI-B). The tutee advances by submitting checkpoints. No agent decides the pace (section III-B).

**Tutee state.** ITAS has no model of what the tutee knows. Postgres stores the notebook cells, the flags for completed checkpoints, and the chat context (section VI-C). The earlier prototype had a knowledge graph for this purpose, and the authors removed it (section III-B).

**Evidence.**

- The teaching layer handled 334 chat messages, and the system recorded 10,628 events (table I).
- The authors report none of the cross-domain errors that they expected from a single agent (section VIII-B).
- They state that they ran no comparison with a single-agent baseline (section IX).
- They state that the pilot gives no learning-outcome data (section IX).
- They tried two and four specialist agents, and they kept three. This is an observation by the authors, with no numbers (section V-C).

**Cost.** This is the only paper of the five that states cost for each interaction.

- One chat question triggers four model calls: three in parallel and then the Synthesizer (cost paper, section on architecture).
- One checkpoint submission triggers one Autograder call, or none when the submission is empty (architecture paper, section V-E).
- One chat question uses a mean of 6,671 input tokens and 767 output tokens across the four agents (cost paper, section VI).
- At the standard price, that is about $0.0039 for each question. At the priority price, it is about $0.0071 (cost paper, equations 1 and 2).
- The authors estimate about 1.9 seconds of added latency against one call (cost paper, discussion).
- They list three savings that they did not build: context caching for each agent, calling only the relevant agent, and replacing the Synthesizer with code (cost paper, future work).

One mismatch between the papers: the cost paper says that earlier work shows that specialization improves quality. The architecture paper says that no controlled comparison exists.

### 2.3 HPO (Hierarchical Pedagogical Oversight)

**Paper.** Saisab Sadhu and Ashim Dhor, "Hierarchical Pedagogical Oversight: A Multi-Agent Adversarial Framework for Reliable AI Tutoring". [arXiv 2512.22496](https://arxiv.org/abs/2512.22496), December 2025. The paper says that it was accepted for presentation at the AAAI 2026 EGSAI community activity. Opened in full.

**Evidence class: comparison with a single prompt, on a benchmark.** No person takes part, and the task is not tutoring.

**What it does.** HPO takes a dialogue, a tutee's line, and a candidate tutor reply. It returns two labels for the tutor reply: whether the tutor found the mistake, and how good the guidance is (section 2.1).

**Roles** (sections 2.2 to 2.4):

| Phase | Roles | Output |
|-------|-------|--------|
| 1. Distillation | Conceptual Analyst, Behavioral Analyst, Trajectory Analyst, in parallel | A "pedagogical briefing" |
| 2. Debate, in five acts | Permissive Critic, Strict Critic, Devil's Advocate | A debate transcript |
| 3. Synthesis | Judge, Stress Analyst, Lead Evaluator | Two labels as JSON |

All roles use Llama-3-8B. Only the Lead Evaluator is fine-tuned (section 2.5).

**Where plain code does the work.** The order of the five acts is fixed. The paper names no other plain-code part.

**Tutee state.** None. Each item is judged alone.

**Evidence.**

- On MRBench, the full system scores a macro F1 of 0.845. A single agent scores 0.695, and GPT-4o scores 0.812 (table 1).
- Without the distillation phase, the score falls to 0.762. Without the Devil's Advocate, it falls to 0.803 (table 2).
- An ensemble of three independent agents scores 0.768 (table 4).
- The "3.3%" gain over GPT-4o in the abstract is 3.3 points of F1.

**Problems that I found in the paper.**

- Section 3.1 says that the single-agent baseline uses Llama-3-70B. Table 4 gives the same score, 0.695, for a single Llama-3-8B agent.
- Table 1 gives a guidance accuracy of 0.89. The confusion matrix in table 3 gives 1,026 correct of 1,214, which is 0.845.
- The paper says that MRBench has 1,214 test dialogues. The MRBench abstract gives 192 conversations and 1,596 responses ([arXiv 2412.09416](https://arxiv.org/abs/2412.09416)).
- The paper cites "Wang and others 2024" for arXiv 2406.10162. That arXiv page lists Denison and others as the authors.

These points lower my trust in the numbers. The paper is a short workshop paper.

**Cost.** Model calls: not stated. One judgment takes 4.2 seconds, against 0.4 seconds for one call of the same model (table 5). The authors call this suitable for batch grading and not for real-time use (section 4).

### 2.4 PETITE

**Paper.** Nurullah Eymen Özdemir and Erhan Oztop, "Enhancing LLM Problem Solving via Tutor-Student Multi-Agent Interaction". [arXiv 2604.08931](https://arxiv.org/abs/2604.08931), April 2026. The paper says that it is under review. Opened; I read the abstract, introduction, method, results, and limits.

**Evidence class: system metric only, on a code benchmark.** PETITE is not a tutoring system. No person takes part.

**What it does.** Two copies of one model take two roles. A student agent writes code. A tutor agent reviews the code with no reference answer and returns feedback with a decision (abstract, section III).

**Where plain code does the work.** A loop passes the code and the feedback between the two agents. The loop stops when the tutor's text contains a fixed phrase, or at a maximum number of rounds (section III-C, algorithm 1).

**Tutee state.** None. Each agent keeps its own conversation history for one problem.

**Evidence.**

- On 100 problems from the APPS benchmark, with a 7B code model, PETITE with two rounds reaches a success rate of 31.62 ± 2.29% (table I).
- The best baseline, MARS, reaches 30.06 ± 2.65%. The difference is inside the stated ranges (table I).
- The gain over the first solution is 0.83 points (table I).
- The paper has no baseline of one plain call in table I.
- The authors state the main risk: when the tutor wrongly accepts a solution, the loop stops early and accuracy falls (section VI).

**Cost.** One student call and one tutor call for each round (algorithm 1). Mean tokens for each problem: 2,491 with one round, 5,277 with two, and 9,622 with three (table I).

### 2.5 MultiTutor

**Paper.** Edward Sun and LeAnn Tai, "MultiTutor: Collaborative LLM Agents for Multimodal Student Support". Proceedings of the Innovation and Responsibility in AI-Supported Education Workshop, PMLR 273:174-190, 2025. [PMLR page](https://proceedings.mlr.press/v273/sun25a.html). Opened; I read the method, results, conclusion, and case-study appendix from the PDF, and I searched the rest by keyword.

**Evidence class: comparison with a single prompt, by a model's rating.** The paper has no study with people.

**What it does.** It answers a question with a long, structured reply, references, and diagrams or animations. The reply is shown over several rounds (section 2.1). The paper describes no check of an answer from the tutee.

**Roles** (section 2.1):

| Role | Job |
|------|-----|
| Manager | Picks and coordinates the other agents for a question |
| Content Expert | Researches and writes explanations, examples, and problems |
| Researcher | A sub-graph that runs web searches in parallel |
| Scaffolding Agent | Puts the content in an order of rising difficulty |
| Visual Learning Agent | Writes and runs Manim code for images and animations |
| Resource Recommender | Searches for readings and problems |
| Organizer (hidden) | Compiles the final reply |

Each role can use a different model (section 2.1). This does not fit a design with one model.

**Where plain code does the work.** Agents read and update a global state dictionary in place of passing chat messages (section 2.2). The dictionary holds the work on one question. It is not a record of the tutee.

**Tutee state.** None described. The abstract says that the system identifies "knowledge gaps". The method section describes no part that does this. The words "mastery" and "student model" are not in the paper.

**Evidence.**

- The test uses 25 simulated questions from 5 fields (section 2.2).
- GPT-4o rates the replies. Rule-based text metrics add a second view (section 2.3).
- The baselines are two plain models, and the same two models with the research tool (section 2.3).
- The paper reports that MultiTutor rates higher on specificity, depth, and resourcefulness, and about the same on accuracy (section 2.4.1).
- The results are in figures only. The paper gives no numbers that I can cite.

**Cost.** Not stated. The word "cost" is not in the paper.

### 2.6 The sixth paper: the Personalized Curriculum Builder

**Paper.** Vivina Muthamma C L, Monica K P, Thajunnisa, and Sachin K, "Autonomous Multi-Agent Educational Environments". International Journal of Creative Research Thoughts, volume 14, issue 5, May 2026. [PDF](https://ijcrt.org/papers/IJCRT2605872.pdf). Opened; I read the architecture, method, and results sections.

**Evidence class: learning result, but weakly reported.**

**Roles** (section IV-B): an Intake and Profiler Agent, a Curriculum Planner, a Content Sourcing Agent, a Quiz Generator, and an Adaptive Feedback Agent. The paper's "quiz" is a set of multiple-choice questions.

**Where plain code does the work.** A routing rule compares the score with a threshold of 70%. Below it, the flow goes back to the planner (section V-B). The planner then inserts a remedial node before the failed node (section V-C). A loop counter stops endless loops.

**Tutee state.** One shared state vector holds the profile, the dependency graph, the resources, and the assessment log. Redis stores it (section IV-A). All five agents read and write it. This is not a single-writer design.

**Evidence.**

- A user study reports a normalized learning gain of 0.64 for the adaptive loop, against 0.27 for a fixed linear path (section VI-B).
- I found no group size and no statistical test in the paper.
- The comparison is an adaptive loop against a fixed path. It is not several roles against a single prompt.

**Cost.** Model calls: not stated.

## 3. Other systems and studies

### 3.1 ES-LLMs: plain code decides, and one model call writes

**Paper.** Nizam Kadir, "From Untamed Black Box to Interpretable Pedagogical Orchestration: The Ensemble of Specialized LLMs Architecture for Adaptive Tutoring". [arXiv 2603.23990](https://arxiv.org/abs/2603.23990). The arXiv page says that AIED 2026 accepted it as a full paper. Opened in full.

**Evidence class: comparison with a single prompt.** Expert ratings and simulated tutees. No human tutees.

- The "agents" are sets of rules in plain code. They propose actions such as a hint level or the next problem (table 1a).
- A rule-based orchestrator picks the action by a fixed priority: safety, then assessment, then feedback, then scaffolding, then motivation (section 3.4).
- A BKT model for each of the paper's "skills" holds the tutee state. Code updates it after each attempt (section 3.2).
- One model call writes the reply from the chosen actions and a compact context. The model does not choose the action (section 3.5).
- A Domain Expert Client supplies short hint content (table 1b). The paper does not say whether it calls a model.
- The baseline is one call of the same model that decides and writes in one prompt (section 4.2).
- Six human experts preferred ES-LLMs in 91.7% of 144 paired ratings (section 5.2).
- In 2,400 simulated runs, ES-LLMs kept the "attempt before hint" rule in 100% of cases. The baseline kept it in 62.4% (table 2).
- The baseline had the higher simulated gain, 0.70 against 0.40, with far more hints (section 5.1).
- ES-LLMs used 590 tokens for each reply, against 1,300 for the baseline (table 2). The authors credit prompts that carry only the context for the decision.
- Limits that the author states: the numbers come from simulated tutees, and the scope was single-problem mathematics (section 6.5).
- The author adds that the findings may not hold for open-ended domains or for the paper's "multi-session interactions". Both describe Suro.
- The author also notes that a stronger baseline could change the result (section 6.5).

### 3.2 Ruffle&Riley: a script from a lesson text, and two agents

**Paper.** Robin Schmucker, Meng Xia, Amos Azaria, and Tom Mitchell, "Ruffle&Riley: Insights from Designing and Evaluating a Large Language Model-Based Conversational Tutoring System". [arXiv 2404.17460](https://arxiv.org/abs/2404.17460), 2024. Opened; I read the design and results sections.

**Evidence class: learning result.** Two online studies with 200 participants in total. The second study's participants were adults from 18 to over 55 (section 6, "Participation").

- Before teaching, three separate prompts turn a lesson text into a script: questions, then solutions, then the expected points for each question (section 3, "AI-Assisted Tutoring Script Authoring").
- Two agents then run the script. One plays a student that the participant teaches. One plays a professor that helps on request and asks for a revision after an error (section 3, "Tutoring Script Orchestration").
- The system keeps the participant's state only in the chat log (same section).
- A turn manager in code coordinates the model calls (same section).
- The baselines are reading alone, and two chatbots that ask review questions and then show the correctness and a sample solution (section 4, "Conditions").
- Those chatbots are scripted. They are not single-prompt tutors.
- The first study found no significant difference in post-test scores between the four conditions (section 5, "Learning Performance").
- The second study, with 100 participants, again found no significant difference from reading. Participants took 20.8 minutes with the system and 5.5 minutes to read (section 6, "Learning Performance" and "Learning Experience").
- Participants rated the system as more helpful than the simpler chatbots (section 5, "Learning Experience").

This is the only paper here that tests a two-role tutor on a text of the same kind as a Suro material, with a learning measure. It found no learning gain over reading.

### 3.3 Verify first, then reply

**Paper.** Nico Daheim, Jakub Macina, Manu Kapur, Iryna Gurevych, and Mrinmaya Sachan, "Stepwise Verification and Remediation of Student Reasoning Errors with Large Language Model Tutors". [arXiv 2407.09136](https://arxiv.org/abs/2407.09136), 2024. Opened; I read the introduction, method, and human evaluation.

**Evidence class: comparison with a single prompt, by teacher ratings.** No learning measure.

- One model first finds the tutee's error. A second call then writes the reply with that finding (figure 1).
- The baseline writes the reply directly from the dialogue.
- Teachers rated the replies as more targeted, more correct, and more actionable with the verify-first design (table 3).
- Replies were much more often correct when the error description was correct (table 5).
- Finding the error is hard for current models (table 1).
- Agreement between raters was low: Cohen's kappa from 0.13 to 0.25 (section 6.3).

### 3.4 A verifier can also hurt

**Paper.** Tahreem Yasir and others, "When Verification Hurts: Asymmetric Effects of Multi-Agent Feedback in Logic Proof Tutoring". [arXiv 2603.27076](https://arxiv.org/abs/2603.27076), March 2026. Opened; I read the abstract, the pipeline section, and parts of the results.

**Evidence class: comparison with a single prompt.** Simulated tutees and expert raters. No learning measure with people.

- The paper compares three pipelines on 516 proof states: a Tutor, a Teacher with the full derivation, and a Tutor followed by a Judge (abstract, section 4).
- The Judge reads the tutee's proof line and the Tutor's feedback. It then improves or replaces the feedback (section 4.4).
- A check helps when the feedback before it is below 70% accurate. It lowers performance by 4 to 6 points when the feedback is above 85% accurate (abstract).
- A model plays the tutee. Its answers are generated once and used again in each pipeline (section 4).
- Domain experts also rated the feedback for failure types (section 6.4). I did not read those results in detail.

### 3.5 A fixed state machine with a model inside

**Paper.** Sankalan Pal Chowdhury, Vilém Zouhar, and Mrinmaya Sachan, "AutoTutor meets Large Language Models: A Language Model Tutor with Rich Pedagogy and Guardrails". Learning@Scale 2024. [arXiv 2402.09216](https://arxiv.org/abs/2402.09216). Opened; I read the abstract, introduction, and parts of the method.

**Evidence class: comparison with a single prompt.** A simulated tutee and human raters.

- A hand-made finite state transducer holds the teaching strategy. A model fills in the content of each state (abstract).
- The authors report a better overall score than an instructed but free-form GPT-4, with an AI-simulated tutee (introduction).
- One version reads only the numbers in the tutee's reply, which the authors call a major limit (method section).

### 3.6 More than one assistant, with a learning measure

**Paper.** Harsh Kumar, Jace Mu, Jonathan Vincentius, and Ashton Anderson, "Human Thinking under Plural LLM Assistance: Mathematical Problem Solving and Open-Ended Writing". [arXiv 2604.02677](https://arxiv.org/abs/2604.02677), version 2, July 2026. A working draft. Opened; I read the abstract and the results of the first experiment.

**Evidence class: learning result.** It does not test how a tutor's jobs are arranged.

- In a mathematics task with 315 valid participants, test accuracy without help was about 42% with no agent, 59% with a tutor, and 65% with a tutor and two peer agents (experiment 1 results).
- The difference between the tutor alone and the tutor with peers was not significant (p = .307).
- The study had fewer participants than its power analysis required, and its planned model did not converge (same section).
- The extra agents here are visible peers who make mistakes. They are not hidden jobs behind one tutor.

### 3.7 Systems read in part or by abstract only

| Paper | What it adds | How far I read |
|-------|--------------|----------------|
| GenMentor, [arXiv 2501.15749](https://arxiv.org/abs/2501.15749), WWW 2025 industry track | A profiler model keeps a tutee profile and updates it from interactions. Twenty employees rated the system in a questionnaire. No learning measure and no baseline in that study. | Sections 4.2 and 6 |
| Learn Your Way, [arXiv 2509.13348](https://arxiv.org/abs/2509.13348), Google, 2025 | A two-phase transformation of a textbook section with one model. Sixty participants aged 15 to 18. Higher scores than a PDF reader right after and three days later (p = 0.03 each). It is not a dialogue tutor. | The method and study sections |
| EDF and Copa, [arXiv 2602.01415](https://arxiv.org/abs/2602.01415), AIED 2026 | Separates the inference of the tutee's state, the teaching decision, and the feedback. A high school classroom study. The authors state that it is not a randomized trial and that it compares with no alternative. | The abstract and the limits |
| Kim and others, [arXiv 2512.08296](https://arxiv.org/abs/2512.08296) | A general study of agent designs, not of tutoring. Results range from +80.8% to -70.0% against one agent, by task. Independent agents amplify errors 17.2 times, and a central coordinator holds this to 4.4 times. | The abstract and the introduction |
| GraphMASAL, [arXiv 2511.11035](https://arxiv.org/abs/2511.11035) | Three roles (Diagnostician, Planner, Tutor) over a knowledge graph. Automated evaluation. | Abstract only |
| DeepTutor, [arXiv 2604.26962](https://arxiv.org/abs/2604.26962) | An open-source framework with a memory of the tutee. It defines its own benchmark, also named TutorBench. That is not the TutorBench in the earlier research file. | Abstract only |
| TreeInstruct, [arXiv 2406.11709](https://arxiv.org/abs/2406.11709), EMNLP 2024 Findings | An instructor that plans questions from an estimate of the tutee's knowledge, for code debugging. | Abstract only |
| StratL, [arXiv 2410.03781](https://arxiv.org/abs/2410.03781) | A transition graph steers the model through a tutoring plan. A field study with 17 high school participants. | Abstract only |
| Voting protocols for tutoring agents, [arXiv 2606.08030](https://arxiv.org/abs/2606.08030) | Four role agents vote on the reply. 1,200 simulated interactions. | Abstract only |
| Single-agent and multi-agent essay grading, [arXiv 2601.22386](https://arxiv.org/abs/2601.22386) | Three specialist graders and a chairman, against one grader. Neither wins overall. Two examples for each score level raise agreement by about 26% for both. | Abstract only |

## 4. What the evidence supports

### 4.1 Evidence class by system

| System | Human tutees | Learning measure | Baseline of one prompt | Class |
|--------|--------------|------------------|------------------------|-------|
| IntelliCode | No | No | No | System metric only |
| ITAS | 5 | No | No | System metric only |
| HPO | No | No | Yes, on a benchmark | Comparison with a single prompt |
| PETITE | No | No | No | System metric only |
| MultiTutor | No | No | Yes, by a model's rating | Comparison with a single prompt |
| Personalized Curriculum Builder | Yes, number not given | Yes | No. The baseline is a fixed path. | Learning result, weakly reported |
| ES-LLMs | No. Six expert raters. | Simulated only | Yes | Comparison with a single prompt |
| Ruffle&Riley | 200 | Yes | No. Scripted question chatbots and reading. | Learning result: no significant gain |
| Verify first (Daheim) | No. Teacher raters. | No | Yes | Comparison with a single prompt |
| When Verification Hurts | No. Expert raters. | Simulated only | Yes: the Tutor alone | Comparison with a single prompt |
| MWPTutor | No. Human raters. | No | Yes | Comparison with a single prompt |
| Plural assistance (Kumar) | 315 | Yes | A single tutor | Learning result: not significant |

### 4.2 Cost in model calls

| System | Model calls, as the paper states them |
|--------|---------------------------------------|
| IntelliCode | Not stated |
| ITAS | Four for each chat question. One for each checkpoint submission, or none when it is empty. |
| HPO | Not stated. Nine roles in three phases. 4.2 seconds against 0.4 seconds for one call. |
| PETITE | Two for each round, for one to three rounds |
| MultiTutor | Not stated |
| Personalized Curriculum Builder | Not stated |
| ES-LLMs | One for each tutor reply, as the paper states. Whether the Domain Expert Client adds a call is not stated. |
| Ruffle&Riley | Three prompts once for the script. Calls in the dialogue: not stated. |
| Verify first (Daheim) | Two stages for each reply: verify, then write (figure 1). Calls: not stated. |

A chat question in ITAS and a reply in ES-LLMs are not a Suro step. This file does not convert these counts to a cost for each step.

### 4.3 The summary's three "success factors"

- **Separate generation from evaluation.** The support is from ratings and benchmarks: Daheim (section 3.3), HPO (section 2.3), and PETITE (section 2.4). One paper finds that a check can lower quality (section 3.4). No paper measures learning.
- **One stored state with a single writer.** IntelliCode describes it. ES-LLMs keeps its state in code. No paper compares a single writer with several writers.
- **Structured data between roles.** ITAS, IntelliCode, and the Personalized Curriculum Builder use it. ITAS reports that shorter schemas reduced filler. No paper compares structured data with free text.

### 4.4 Limits of this evidence

- Most of these papers are preprints or workshop papers. Three name a peer-reviewed venue: IntelliCode (EACL demonstrations, confirmed on the ACL Anthology), ES-LLMs (AIED, by its arXiv page), and MWPTutor (Learning@Scale, by its arXiv page).
- Most systems teach programming or mathematics, where code tests or a known answer check the tutee's work. Suro judges written explanations.
- No paper here teaches from a material that the tutee chose. Ruffle&Riley and Learn Your Way start from a text that the researchers chose.
- Most human studies are with school or university participants. Ruffle&Riley's second study has adult participants, in one sitting. No study follows adults over several days.
- Model versions change fast. A failure of a single prompt with one model may not hold for a later model.

## What fits Suro's limits and what does not

These points connect the findings to Suro. They state facts and options. They do not choose the arrangement of jobs.

### Suro's limits, as the earlier decisions state them

- One teaching model for each session, because a prompt cache belongs to one model.
- A learner allowance of $4 a month.
- The material is the scope.
- The session flow is decided in [issue 9](https://github.com/calmxz/Suro/issues/9).
- One stored record for each concept, by ADR 0003.

### Suro's working job names against the papers

The names in the first column are working names, not glossary terms.

| Working name | Closest published part | Evidence class of that paper |
|--------------|------------------------|------------------------------|
| Reader and splitter | Ruffle&Riley's three prompts that turn a lesson text into questions, solutions, and expected points | Learning result: no significant gain |
| Tutor | Every system | Mixed |
| Judge | The ITAS Autograder: one separate model call with grading instructions for the checkpoint, and a boolean with a reason | System metric only |
| Judge, inside the tutor's call | Ruffle&Riley: the student agent tracks which expected points the participant has covered | Learning result: no significant gain |
| Gap finder | The Guidance Agent in ITAS (`conceptual_gap`), the verifier in Daheim, the remediation rule in the Personalized Curriculum Builder | System metric, comparison, and weak learning result |
| Source finder and checker | The Researcher and Resource Recommender in MultiTutor, and the Content Sourcing Agent in the Personalized Curriculum Builder. Both find pages. Neither checks a stated fact against a page. | Comparison by a model's rating; weak learning result |
| Note writer | The compact context in ES-LLMs, built by code. The "pedagogical briefing" in HPO, built by three model calls. | Comparison with a single prompt |

No paper that I opened tests a judge of a free-text explanation against a mastery criterion. The earlier research file lists the same point as not verified.

### What fits

- **Plain code as the only writer of the record.** IntelliCode and ES-LLMs both do this. It matches ADR 0003. The evidence is a design description and one comparison on rule keeping.
- **Plain code for the fixed parts of the flow.** In ES-LLMs, code enforces "attempt before hint" and hint limits, and it kept them in 100% of simulated runs. Issue 9 has rules of the same kind: three tries, no verdict question straight after an explanation, and no cut inside a step.
- **A judge in its own call, with the criterion injected at call time.** The ITAS Autograder has this shape. Suro's two judge tests also ran the judge as its own call.
- **A check before any model call.** ITAS answers an empty submission in code, with no model call.
- **A short, structured context in place of the old conversation.** ES-LLMs credits this for its lower token use. Issue 9 already decides this for the return after a pause.
- **Short schemas.** ITAS cut each schema to three or four fields. Suro's verdict with one sentence is of that size.
- **One model for all roles.** ITAS uses one model for its four teaching agents. HPO and PETITE use one base model for every role.
- **Preparing the material once, in separate prompts.** Ruffle&Riley does this before teaching. Issue 9 has Suro write the objectives, the concepts, and the mastery criteria once.

### What does not fit, or fits only at a cost

- **Several model calls for each reply.** ITAS makes four. Its domains are video, code, and guidance. Suro has one domain, the material.
- **A debate for each judgment.** HPO takes about ten times as long as one call. It also judges a tutor's reply, not a tutee's answer, and its authors call it unfit for real-time use.
- **A different model for each role.** MultiTutor does this. It conflicts with one teaching model for each session.
- **A separate prompt for each role, with caching.** The ITAS cost paper describes caching as a saving for each agent separately. Whether roles with different prompts can share Suro's cached material is not answered by these papers.
- **Review scheduling by SM-2 and the 40/50/10 rule.** IntelliCode has both. Its evidence is ten simulated runs. [Issue 8](https://github.com/calmxz/Suro/issues/8) decides that time alone changes nothing in v1, and the Suro map still has review scheduling open.
- **An engagement monitor, an instructor report, video agents, and animation agents.** These serve a course with an instructor, or content beyond text. They are not in Suro's v1.
- **Web research for each question.** MultiTutor and the Personalized Curriculum Builder search the web for content. In Suro, the material is the scope, and a source only supports a fact beyond it.
- **A numeric estimate for each concept, such as BKT.** IntelliCode and ES-LLMs update a number from right or wrong attempts. Issue 8 decides that the latest verdict sets the state of a concept, which is a different rule.

### Options that the evidence leaves open

Each option has the evidence that bears on it. None has a learning result behind it.

1. **Tutor and judge in one call, or in two.** Two calls: Daheim's teacher ratings favor a check before the reply. One call: the logic-proof paper finds that a check lowers quality when the first output is already reliable. Neither paper judges a free-text explanation against a mastery criterion.
2. **The gap finder as its own call, or as part of the judge's output.** ITAS returns a `conceptual_gap` field from a separate agent. Daheim's verifier returns an error description that the reply then uses. No paper compares the two.
3. **The teaching decision in code, or in the tutor's prompt.** ES-LLMs and MWPTutor put it in code and report better rule keeping than a free-form prompt. Both teach mathematics with known answers. The earlier research file reports that a prompt alone could not sequence multi-part problems in one trial.
4. **The note after a pause from code, or from a model call.** ES-LLMs builds its context in code. HPO builds its briefing with three model calls, and the briefing matters most in its ablation. HPO's task is not tutoring.
5. **How many jobs get a call at all.** ITAS found that four specialist agents added overhead with no fewer failures than three. It gives no numbers.

## Points that bear on Suro's earlier decisions

I found nothing that contradicts a decision in issue 9, ADR 0003, or the glossary.

Three points correct or sharpen the first reading in the comment on issue 28. That reading is not a decision.

- The reading says that three critics mean about three times the cost of a judgment. HPO has nine roles in three phases, and it reports about ten times the latency of one call.
- The reading treats HPO's critics as judges of a conceptual answer. HPO judges a tutor's reply.
- The reading notes that several named systems teach programming. IntelliCode and ITAS teach programming. PETITE generates code and teaches no one. HPO uses mathematics dialogues, and MultiTutor answers questions in five fields.

One result is a caution, not a contradiction. Ruffle&Riley has the closest shape to Suro: a text, a script from it, and a dialogue in which the tutee explains. It found no learning gain over reading, and it took about four times as long.

## Not verified

- Whether IntelliCode's published EACL version differs from arXiv version 1. I read only the arXiv version.
- The results of MultiTutor as numbers. The paper gives them only in figures.
- The "maritime architectures" in the summary. I ran one web search and found no such paper.
- The list of papers behind the summary. It was never given, so other papers may stand behind it.
- The claim in the ITAS cost paper that earlier work shows that specialization improves quality. A keyword search of the prototype paper ([arXiv 2504.18603](https://arxiv.org/abs/2504.18603)) found no measured comparison. I did not read that paper in full.
- The group size and any statistical test in the Personalized Curriculum Builder study. A keyword search of the whole paper found neither.
- The peer-review standard of the International Journal of Creative Research Thoughts.
- The acceptance of HPO at the AAAI 2026 EGSAI activity, and of ES-LLMs at AIED 2026. Each comes from the paper or its arXiv page, not from the venue.
- The full results tables of Daheim and others, of "When Verification Hurts", and of MWPTutor. I read the captions and the summary text, not every row.
- Everything in the table in section 3.7 that is marked "abstract only".
- The number of model calls for each event in IntelliCode, HPO, MultiTutor, and the Personalized Curriculum Builder. No paper states it.
- Whether Suro's prompt cache can be shared by jobs that use different instructions. These papers do not answer it.
- Any study that compares a tutor with several model roles to a single-prompt tutor, with human tutees and a learning measure. I found none. A search that finds none does not prove that none exists.
- Any study of how well a model judges an adult's free-text explanation against a stated criterion. I found none here, as in the earlier research.

## References

Opened in full, or in the parts named in the text:

- Daheim, N., Macina, J., Kapur, M., Gurevych, I., and Sachan, M. (2024). Stepwise verification and remediation of student reasoning errors with large language model tutors. https://arxiv.org/abs/2407.09136
- David, J., and Ghosh, S. (2026). IntelliCode: A multi-agent LLM tutoring system with centralized learner modeling. *Proceedings of EACL 2026, Volume 3: System Demonstrations*, 129-138. https://aclanthology.org/2026.eacl-demo.10/ and https://arxiv.org/abs/2512.18669
- Elhaimeur, I., and Chrisochoides, N. (2026a). ITAS: A multi-agent architecture for LLM-based intelligent tutoring. https://arxiv.org/abs/2604.24808
- Elhaimeur, I., and Chrisochoides, N. (2026b). Latency and cost of multi-agent intelligent tutoring at scale. https://arxiv.org/abs/2604.24110
- Elhaimeur, I., and Chrisochoides, N. (2026c). From prototype to classroom: An intelligent tutoring system for quantum education. https://arxiv.org/abs/2604.24807
- Kadir, N. (2026). From untamed black box to interpretable pedagogical orchestration: The ensemble of specialized LLMs architecture for adaptive tutoring. https://arxiv.org/abs/2603.23990
- Kumar, H., Mu, J., Vincentius, J., and Anderson, A. (2026). Human thinking under plural LLM assistance: Mathematical problem solving and open-ended writing. https://arxiv.org/abs/2604.02677
- LearnLM Team, Google (2025). Towards an AI-augmented textbook. https://arxiv.org/abs/2509.13348
- Muthamma C L, V., Monica K P, Thajunnisa, and Sachin K (2026). Autonomous multi-agent educational environments. *International Journal of Creative Research Thoughts*, 14(5). https://ijcrt.org/papers/IJCRT2605872.pdf
- Özdemir, N. E., and Oztop, E. (2026). Enhancing LLM problem solving via tutor-student multi-agent interaction. https://arxiv.org/abs/2604.08931
- Pal Chowdhury, S., Zouhar, V., and Sachan, M. (2024). AutoTutor meets large language models: A language model tutor with rich pedagogy and guardrails. *Learning@Scale 2024*. https://arxiv.org/abs/2402.09216
- Sadhu, S., and Dhor, A. (2025). Hierarchical pedagogical oversight: A multi-agent adversarial framework for reliable AI tutoring. https://arxiv.org/abs/2512.22496
- Schmucker, R., Xia, M., Azaria, A., and Mitchell, T. (2024). Ruffle&Riley: Insights from designing and evaluating a large language model-based conversational tutoring system. https://arxiv.org/abs/2404.17460
- Sun, E., and Tai, L. (2025). MultiTutor: Collaborative LLM agents for multimodal student support. *Proceedings of the Innovation and Responsibility in AI-Supported Education Workshop*, PMLR 273, 174-190. https://proceedings.mlr.press/v273/sun25a.html
- Wang, T., Zhan, Y., Lian, J., and others (2025). LLM-powered multi-agent framework for goal-oriented learning in intelligent tutoring system. *WWW 2025, Industry Track*. https://arxiv.org/abs/2501.15749
- Yasir, T., Tithi, S. D., Tabarsi, B., and others (2026). When verification hurts: Asymmetric effects of multi-agent feedback in logic proof tutoring. https://arxiv.org/abs/2603.27076

Opened in part or by abstract only:

- Cohn, C., Guo, S., Rayala, S., and others (2026). Evidence-Decision-Feedback: Theory-driven adaptive scaffolding for LLM agents. https://arxiv.org/abs/2602.01415
- Denison, C., MacDiarmid, M., Barez, F., and others (2024). Sycophancy to subterfuge: Investigating reward-tampering in large language models. https://arxiv.org/abs/2406.10162
- Elhaimeur, I., and Chrisochoides, N. (2025). Toward personalizing quantum computing education: An evolutionary LLM-powered approach. https://arxiv.org/abs/2504.18603
- Idowu, J. A., and Almasoud, A. (2026). Specialists or generalists? Multi-agent and single-agent LLMs for essay grading. https://arxiv.org/abs/2601.22386
- Kargupta, P., Agarwal, I., Hakkani-Tur, D., and Han, J. (2024). Instruct, not assist: LLM-based multi-turn planning and hierarchical questioning for Socratic code debugging. https://arxiv.org/abs/2406.11709
- Kim, Y., Gu, K., Park, C., and others (2025). Towards a science of scaling agent systems. https://arxiv.org/abs/2512.08296
- Maurya, K. K., Srivatsa, K. V. A., Petukhova, K., and Kochmar, E. (2024). Unifying AI tutor evaluation: An evaluation taxonomy for pedagogical ability assessment of LLM-powered AI tutors. https://arxiv.org/abs/2412.09416
- Puech, R., Macina, J., Chatain, J., Sachan, M., and Kapur, M. (2024). Towards the pedagogical steering of large language models for tutoring: A case study with modeling productive failure. https://arxiv.org/abs/2410.03781
- Qiu, E. S., and Gill, J. (2026). Voting protocols as coordination mechanisms for role-constrained multi-agent tutoring systems. https://arxiv.org/abs/2606.08030
- Zeng, B., Liu, M., and Zhen, Z. (2025). GraphMASAL: A graph-based multi-agent system for adaptive learning. https://arxiv.org/abs/2511.11035
- Zhao, B., Zhang, J., Ren, X., and others (2026). DeepTutor: Towards agentic personalized tutoring. https://arxiv.org/abs/2604.26962
