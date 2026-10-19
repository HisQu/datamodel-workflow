# R2 · Learning reusable procedural knowledge: literature and claim audit

Checked **2026-10-19 UTC**. The supplied label `2026-10-20` is not a capture date. The original report states 19 October 2026. Supplying model: **unspecified in the original**. Report: [research-literature.md](../2026-10-20-r1-r2/research-literature.md). Machine-readable identities, checked routes, version relations and complete report passages: [r2-sources.json](../2026-10-20-r1-r2/r2-sources.json).

**Totals:** 34/34 P identities resolved; 29 bibliographies verified, 5 corrected (including version/role precision), 0 unresolvable. 64 substantive report claim bundles checked: 9 supported, 51 qualified, 3 contradicted, 1 not verifiable. All 14 evaluation rows also have 70 individual mechanism/design/variance/scorer/limitation checks in JSON. 10 unsupported propositions are flagged separately; they overlap bundle outcomes and are not extra sources or claims.

The report was read in full, including its 34-entry bibliography and BibTeX. Every factual, inference and recommendation-bearing prose paragraph/table row before the bibliography appears in the ledger. Headings, the reading key, table headers and the recommendations introduction are structural, not extra claim units. A bundle can contain supported parts plus a correction; its aggregate verdict is conservative. Exact original passages and component verdicts are in JSON. Opaque original browser citation markers do not reconstruct the supplier?s browser session; bibliography identities and claims were independently checked. A **verified identity** is distinct from successful access and from **supported claims**. No experiments were rerun. Primary texts were selectively skimmed at the named sections; none is marked fully read or studied.

Only this audit and its manifest are owned outputs. Originals remain unchanged; no commits/pushes, legacy edits, catalog/metadata/wiki changes, new LIT assignments or delegated work. Public retrievals, extracted texts and raw retrieval status are in ignored `docs/research/corpus/r2-audit/`. Duplicate components must reuse the integrator’s existing identity: Voyager, ExpeL, AWM, TextGrad, GEPA and SkillLearnBench are represented once here; DSPy and SkillWeaver are not added as incidental new sources. Existing LIT IDs are reused only where an exact catalog match exists; no ID is guessed.

## Source evidence and identities

All source dates below are publication dates; all checks use the actual date above. Report P IDs are local to this report, never global source IDs. The proposed keys in JSON are merge candidates, not allocations. Access failures stay in `checked_urls`; `verified_urls` excludes challenge pages and index-only evidence. For P30/P34, identity is verified from official indexed records but original fulltext reading remains incomplete.

### P1 · Voyager: An Open-Ended Embodied Agent with Large Language Models

**Citation:** Wang, Guanzhi; Xie, Yuqi; Jiang, Yunfan; Mandlekar, Ajay; Xiao, Chaowei; Zhu, Yuke; Fan, Linxi; Anandkumar, Anima. *Voyager: An Open-Ended Embodied Agent with Large Language Models*. Transactions on Machine Learning Research (March 2024); arXiv preprint 2023, 2024. arXiv:2305.16291. **Bibliography: corrected.** [Primary route](https://arxiv.org/html/2305.16291).

**Identity/access:** The 2023 arXiv citation exists, but the late-2026 review should acknowledge Transactions on Machine Learning Research, March 2024. Retain the original arXiv identity; do not mint a second Voyager source.

**Reading scope:** arXiv:2305.16291v2, §§2–4, Tables 1–2, Appendix B.4 and B.5; TMLR publisher PDF indexed title/header only. **Claim assessment:** Minecraft exploration and new-world skill transfer are supported. Table 1 explicitly averages three trials and gives ± values; Table 2 also reports three trials. The report understates uncertainty reporting. GPT-4 self-verification participates in acquisition, so environmental item/distance metrics are more independent than the entire learning loop. Appendix B.5 reports similar performance for GPT-4-0314 and GPT-4-0613: retain this positive model-version result.

### P2 · ExpeL: LLM Agents Are Experiential Learners

**Citation:** Zhao, Andrew; Huang, Daniel; Xu, Quentin; Lin, Matthieu; Liu, Yong-Jin; Huang, Gao. *ExpeL: LLM Agents Are Experiential Learners*. AAAI 38(17):19632–19642, 2024. DOI 10.1609/aaai.v38i17.29936. arXiv:2308.10144. **Bibliography: verified.** [Primary route](https://arxiv.org/html/2308.10144).

**Identity/access:** Authors, title, AAAI 38(17):19632–19642 (2024), DOI 10.1609/aaai.v38i17.29936 match. DOI route returned a browser challenge rather than publisher content; the primary citation export was available through indexed publisher text.

**Reading scope:** arXiv:2308.10144v3, §§4–6 and §5.1; AAAI publisher citation export indexed metadata. **Claim assessment:** Training experience collection, insight extraction and one-attempt unseen-task evaluation are supported by §4. Section 5.1 explicitly reports four-fold validation, mean and standard error over folds. These are fold estimates, not four independent optimizer seeds. Outcomes use benchmark exact match/environment success. The report’s vague variance cell should be replaced with the actual protocol.

### P3 · Reflexion: Language Agents with Verbal Reinforcement Learning

**Citation:** Shinn, Noah; Cassano, Federico; Gopinath, Ashwin; Narasimhan, Karthik; Yao, Shunyu. *Reflexion: Language Agents with Verbal Reinforcement Learning*. NeurIPS 36:8634–8652, 2023. DOI 10.52202/075280-0377. arXiv:2303.11366. **Bibliography: verified.** [Primary route](https://arxiv.org/html/2303.11366).

**Identity/access:** The five-author NeurIPS publication matches the report. The arXiv record also lists Edward Berman, who is absent from the five-author proceedings record. Preserve version-specific authors rather than silently replacing the published list with arXiv metadata. Publisher DOI is 10.52202/075280-0377.

**Reading scope:** arXiv:2303.11366v4, §§3–5; NeurIPS 2023 landing-page citation metadata. **Claim assessment:** Verbal reflection stored in episodic memory without weight updates is supported. §4 uses repeated trials on the same task, environment feedback and code tests; feedback can also be internally simulated. This is not itself evidence of deployment on a fresh distribution or of universally calibrated self-criticism.

### P4 · Self-Refine: Iterative Refinement with Self-Feedback

**Citation:** Madaan, Aman; Tandon, Niket; Gupta, Prakhar; Hallinan, Skyler; Gao, Luyu; Wiegreffe, Sarah; Alon, Uri; Dziri, Nouha; Prabhumoye, Shrimai; Yang, Yiming; Gupta, Shashank; Majumder, Bodhisattwa Prasad; Hermann, Katherine; Welleck, Sean; Yazdanbakhsh, Amir; Clark, Peter. *Self-Refine: Iterative Refinement with Self-Feedback*. NeurIPS 36, 2023. DOI 10.52202/075280-2019. arXiv:2303.17651. **Bibliography: verified.** [Primary route](https://arxiv.org/html/2303.17651).

**Identity/access:** The report’s 16 authors, title and NeurIPS 36 (2023) match. Publisher metadata supplies DOI 10.52202/075280-2019, omitted rather than misstated in the report.

**Reading scope:** arXiv:2303.17651v2, §§2–4 and §6; NeurIPS 2023 landing page. **Claim assessment:** The same LM generates, critiques and refines an answer in §2. Seven-task evaluation in §3 supports within-instance improvement in the paper’s settings. It is not a persistent shared skill library. Evaluation includes human and automatic metrics; critique generation and final evaluation should not be conflated.

### P5 · Large Language Models Are Human-Level Prompt Engineers

**Citation:** Zhou, Yongchao; Muresanu, Andrei Ioan; Han, Ziwen; Paster, Keiran; Pitis, Silviu; Chan, Harris; Ba, Jimmy. *Large Language Models Are Human-Level Prompt Engineers*. ICLR 2023, 2023. arXiv:2211.01910. **Bibliography: verified.** [Primary route](https://arxiv.org/html/2211.01910).

**Identity/access:** Seven authors and title match; initial arXiv year is 2022 and conference year is ICLR 2023. The report correctly uses the conference year.

**Reading scope:** arXiv:2211.01910v2, abstract and §3; ICLR publisher PDF indexed header. **Claim assessment:** APE generates candidate natural-language programs and selects them by a score function; the mechanism claim is supported. No claim here treats an abstract match as a full assessment of variance, leakage, or scorer independence.

### P6 · Automatic Prompt Optimization with “Gradient Descent” and Beam Search

**Citation:** Pryzant, Reid; Iter, Dan; Li, Jerry; Lee, Yin; Zhu, Chenguang; Zeng, Michael. *Automatic Prompt Optimization with “Gradient Descent” and Beam Search*. EMNLP 2023:7957–7968, 2023. DOI 10.18653/v1/2023.emnlp-main.494. **Bibliography: verified.** [Primary route](https://aclanthology.org/2023.emnlp-main.494/).

**Identity/access:** Six authors, EMNLP 2023 pages 7957–7968 and DOI 10.18653/v1/2023.emnlp-main.494 match.

**Reading scope:** EMNLP 2023 PDF, §§2–3, especially §3.2, results and Limitations. **Claim assessment:** Textual criticism, semantically opposed edits, beam search and bandit candidate selection are supported. The up-to-31% statement is the paper’s own improvement claim, not a universal gain. §3.2 uses 50 development and 150 test examples per task, averages three experimental trials and reports binary F1 by max-pooling over the final beam. Thus independent labels do not alone prove selection-independent testing; preserve this selection detail.

### P7 · Large Language Models as Optimizers

**Citation:** Yang, Chengrun; Wang, Xuezhi; Lu, Yifeng; Liu, Hanxiao; Le, Quoc V.; Zhou, Denny; Chen, Xinyun. *Large Language Models as Optimizers*. ICLR 2024, 2024. arXiv:2309.03409. **Bibliography: verified.** [Primary route](https://arxiv.org/html/2309.03409).

**Identity/access:** Seven authors and title match. Comments explicitly identify ICLR 2024; arXiv first submission is 2023.

**Reading scope:** arXiv:2309.03409v3, abstract and §§2,4–5; arXiv Comments field. **Claim assessment:** OPRO feeds prior candidates and values into an LM optimizer, then evaluates new solutions. This supports the mechanism, not a guarantee that every optimized prompt transfers.

### P8 · Promptbreeder: Self-Referential Self-Improvement via Prompt Evolution

**Citation:** Fernando, Chrisantha; Banarse, Dylan Sunil; Michalewski, Henryk; Osindero, Simon; Rocktäschel, Tim. *Promptbreeder: Self-Referential Self-Improvement via Prompt Evolution*. ICML 2024, PMLR 235:13481–13544, 2024. arXiv:2309.16797. **Bibliography: verified.** [Primary route](https://arxiv.org/html/2309.16797).

**Identity/access:** Five authors, ICML 2024 PMLR 235:13481–13544 and title match. The inspected arXiv body is the 2023 v1, not a claim to have read every page of the 2024 proceedings version.

**Reading scope:** arXiv:2309.16797v1, §§3–5, Table 1 caption and Appendix I; ICML 2024 PMLR landing metadata. **Claim assessment:** Task prompts and mutation prompts evolve using training fitness. The report omits an important qualification: the paper reports held-out tests, and datasets without provided splits were divided equally before experiments. It must not be used as an example of training-score-only evaluation. Arithmetic/commonsense and hate-speech results are benchmark-scoped.

### P9 · Optimizing Instructions and Demonstrations for Multi-Stage Language Model Programs

**Citation:** Opsahl-Ong, Krista; Ryan, Michael J.; Purtell, Josh; Broman, David; Potts, Christopher; Zaharia, Matei; Khattab, Omar. *Optimizing Instructions and Demonstrations for Multi-Stage Language Model Programs*. EMNLP 2024:9340–9366, 2024. DOI 10.18653/v1/2024.emnlp-main.525. arXiv:2406.11695. **Bibliography: verified.** [Primary route](https://arxiv.org/html/2406.11695).

**Identity/access:** Seven authors, title, EMNLP 2024:9340–9366, DOI 10.18653/v1/2024.emnlp-main.525 match. This MIPRO paper is distinct from the DSPy paper and should not replace its identity.

**Reading scope:** EMNLP 2024 PDF and arXiv:2406.11695v2, §§3–6, Table 2, Appendix B and result discussion. **Claim assessment:** MIPRO’s joint instruction/demonstration search is supported. §5 uses 500 train, 500 development and up to 2,000 test examples, with dataset-specific exceptions. §5.2 and Table 2 explicitly report five runs and Wilcoxon signed-rank tests. The abstract says five of seven and up to 13% accuracy; Table 2 supports a rounded 13-point gain for HotPotQA Conditional: 23.3 versus Bootstrap RS 10.4 (12.9 points). Name this comparator rather than universalizing the gain or assuming all seven programs are multi-stage. The Heart Disease and ordinary Iris results are counterexamples to universal dominance.

### P10 · TextGrad: Automatic “Differentiation” via Text

**Citation:** Yuksekgonul, Mert; Bianchi, Federico; Boen, Joseph; Liu, Sheng; Huang, Zhi; Guestrin, Carlos; Zou, James. *TextGrad: Automatic “Differentiation” via Text*. arXiv preprint 2024; Nature 639:609–616 (2025) published revision, 2024. arXiv:2406.07496. **Bibliography: corrected.** [Primary route](https://arxiv.org/html/2406.07496).

**Identity/access:** Keep the seven-author 2024 preprint version. Add its published version: Mert Yuksekgonul; Federico Bianchi; Joseph Boen; Sheng Liu; Pan Lu; Zhi Huang; Carlos Guestrin; James Zou. Optimizing generative AI by backpropagating language model feedback. Nature 639:609–616 (2025), published 19 March, DOI 10.1038/s41586-025-08661-4. Pan Lu is additional to the preprint list.

**Reading scope:** arXiv:2406.07496v1, §§2–3 and §5; Nature publisher abstract, author list and publication details via web-readable URL. **Claim assessment:** Textual feedback backpropagation through computation graphs is supported. The report’s preprint-only treatment is outdated: a published Nature version exists. Feedback/scoring differs by application, and the preprint describes scientific applications as in-silico proof of concept requiring experimental or clinical validation. No Nature fulltext access is claimed.

### P11 · GEPA: Reflective Prompt Evolution Can Outperform Reinforcement Learning

**Citation:** Agrawal, Lakshya A.; Tan, Shangyin; Soylu, Dilara; Ziems, Noah; Khare, Rishi; Opsahl-Ong, Krista; Singhvi, Arnav; Shandilya, Herumb; Ryan, Michael J.; Jiang, Meng; Potts, Christopher; Sen, Koushik; Dimakis, Alexandros G.; Stoica, Ion; Klein, Dan; Zaharia, Matei; Khattab, Omar. *GEPA: Reflective Prompt Evolution Can Outperform Reinforcement Learning*. ICLR 2026 (acceptance stated in arXiv Comments), 2026. arXiv:2507.19457. **Bibliography: verified.** [Primary route](https://arxiv.org/html/2507.19457).

**Identity/access:** Seventeen authors and title match. First posted 2025; arXiv Comments says accepted ICLR 2026 Oral. Conference year 2026 is supported.

**Reading scope:** arXiv:2507.19457v2, §§2–4, Tables 1–2 and evaluation split paragraph; arXiv acceptance comment. **Claim assessment:** Reflective mutation and Pareto selection are supported. Table 1: Qwen3-8B aggregate GEPA 54.85 versus GRPO 48.91; AIME is a counterexample (32 versus 38). Table 2: GPT-4.1 Mini GEPA 65.22 versus MIPROv2 58.67. Train/validation/test separation is explicit. Preserve the positive cross-model result: Qwen-optimized prompts reach 62.03 on GPT-4.1 Mini versus 53.03 baseline (+9 points), without target-model optimization. No repeated-optimizer-run uncertainty was established in the inspected tables.

### P12 · Agent Workflow Memory

**Citation:** Wang, Zora Zhiruo; Mao, Jiayuan; Fried, Daniel; Neubig, Graham. *Agent Workflow Memory*. ICML 2025, PMLR 267:63897–63911, 2025. arXiv:2409.07429. **Bibliography: verified.** [Primary route](https://arxiv.org/html/2409.07429).

**Identity/access:** Zora Zhiruo Wang; Jiayuan Mao; Daniel Fried; Graham Neubig; ICML 2025, PMLR 267:63897–63911. Preprint first posted 2024. The report’s publication identity is correct.

**Reading scope:** arXiv:2409.07429v1, §§2–3, Tables 1–2 and Mind2Web results; ICML 2025 PMLR landing abstract/metadata. **Claim assessment:** Offline versus online workflow induction is supported. Published abstract reports 24.6% and 51.1% relative gains and 8.9–14 absolute points in cross-task/site/domain settings. In WebArena §3.1, 35.5 versus BrowserGym 23.5 gives 51.1% relative; representation-controlled ax-tree baseline is 15.0, a different comparison. WebArena uses online induction because no training examples exist. These experiments are benchmark shifts, not a measured longitudinal study of changing production websites.

### P13 · GPTSwarm: Language Agents as Optimizable Graphs

**Citation:** Zhuge, Mingchen; Wang, Wenyi; Kirsch, Louis; Faccio, Francesco; Khizbullin, Dmitrii; Schmidhuber, Jürgen. *GPTSwarm: Language Agents as Optimizable Graphs*. ICML 2024, PMLR 235:62743–62767, 2024. arXiv:2402.16823. **Bibliography: verified.** [Primary route](https://arxiv.org/html/2402.16823).

**Identity/access:** The six-author ICML title is GPTSwarm: Language Agents as Optimizable Graphs, PMLR 235:62743–62767 (2024). The current arXiv abstract record shortens the title; do not mistake that revision for a separate paper.

**Reading scope:** arXiv:2402.16823v3, §2; ICML 2024 PMLR abstract/metadata. **Claim assessment:** Nodes represent LM/tool operations and edges their information flow; node prompt and edge connectivity optimization are supported. This is structured agent optimization, not proof of governance for collaborative human knowledge.

### P14 · ProcMEM: Learning Reusable Procedural Memory from Experience via Non-Parametric PPO for LLM Agents

**Citation:** Mi, Qirui; Ma, Zhijian; Yang, Mengyue; Li, Haoxuan; Wang, Yisen; Zhang, Haifeng; Wang, Jun. *ProcMEM: Learning Reusable Procedural Memory from Experience via Non-Parametric PPO for LLM Agents*. arXiv preprint v1 (ProcMEM); renamed v3 (Skill-Pro), 2026. arXiv:2602.01869. **Bibliography: corrected.** [Primary route](https://arxiv.org/html/2602.01869).

**Identity/access:** ProcMEM is the exact valid v1 title (2 February 2026), with the seven reported authors. The unversioned link now resolves to Skill-Pro: Learning Reusable Skills from Experience via Non-Parametric PPO for LLM Agents, v3 (28 May 2026). Correction is to pin v1 or describe the renamed revision, not to call ProcMEM fabricated.

**Reading scope:** arXiv:2602.01869v1, §§3–5, Tables 1–3 and experimental setup; v3 title/abstract comparison. **Claim assessment:** Activation/execution/termination units, semantic gradients, PPO-style verification and score maintenance match v1. §5 reports Mastermind-v0/TextArena and ALFWorld, multiple cross-agent backbones and 50 episodes per setting; component ablations support the paper’s bounded positive result. Its non-parametric gate is not a formal guarantee of monotonically improving deployment performance.

### P15 · SkillsBench: Benchmarking How Well Agent Skills Work Across Diverse Tasks

**Citation:** Li, Xiangyi; Chen, Wenbo; Liu, Yimin; Zheng, Shenghan; Chen, Xiaokun; He, Yifeng; Li, Yubo; You, Bingran; Shen, Haotian; Sun, Jiankai; Wang, Shuyi; Zeng, Qunhong; Wang, Di; Zhao, Xuandong; Wang, Yuanli; Ben Chaim, Roey; Di, Zonglin; Gao, Yipeng; He, Junwei; He, Yizhuo; Jing, Liqiang; Kong, Luyang; Lan, Xin; Li, Jiachen; Li, Songlin; Li, Yijiang; Lin, Yueqian; Liu, Xinyi; Liu, Xuanqing; Lyu, Haoran; Ma, Ze; Wang, Bowei; Wang, Runhui; Wang, Tianyu; Ye, Wengao; Zhang, Yue; Xing, Hanwen; Xue, Yiqi; Dillmann, Steven; Lee, Han-chung. *SkillsBench: Benchmarking How Well Agent Skills Work Across Diverse Tasks*. arXiv preprint v1, 2026. arXiv:2602.12670. **Bibliography: corrected.** [Primary route](https://arxiv.org/html/2602.12670).

**Identity/access:** The supplied 40-author list matches v1. Current v4 has an expanded/reordered author list and revised evaluation; preserve the old version explicitly instead of declaring its authors wrong or mixing v4 counts with v1 findings.

**Reading scope:** arXiv:2602.12670v1, §§3–4, Table 1, Appendix E.1–E.2 and F; v4 author/abstract comparison only. **Claim assessment:** The report matches v1: seven configurations, 86 catalogued/84 evaluated tasks, curated mean +16.2 points, configuration range +13.6 to +23.3, self-generated mean −1.3, Codex/GPT-5.2 −5.6, Opus 4.6 +1.4; 16/84 tasks have negative curated deltas. Self-generated condition is evaluated on five of seven configurations, not all seven. Appendix E reports 1,000-resample bootstrap 95% CIs and a ten-run validation subset after five-run estimates. Hence the report’s uncertainty cell is materially misleading. These are separate skill conditions, not necessarily learned by distilling the same historical trajectories.

### P16 · SkillLearnBench: Benchmarking Continual Learning Methods for Agent Skill Generation on Real-World Tasks

**Citation:** Zhong, Shanshan; Lu, Yi; Ning, Jingjie; Wan, Yibing; Feng, Lihan; Ao, Yuyi; Ribeiro, Leonardo F. R.; Dreyer, Markus; Ammirati, Sean; Xiong, Chenyan. *SkillLearnBench: Benchmarking Continual Learning Methods for Agent Skill Generation on Real-World Tasks*. COLM 2026 (author project page acceptance statement); inspected arXiv v1, 2026. arXiv:2604.20087. **Bibliography: verified.** [Primary route](https://arxiv.org/html/2604.20087).

**Identity/access:** Ten authors/title/arXiv year match. The authors’ project page says COLM 2026 accepted and links OpenReview ulrZEJrNXA; arXiv itself does not establish that venue. Acceptance verified from the author page, not independent proceedings fulltext.

**Reading scope:** arXiv:2604.20087v1, §§3–5, Table 2, Appendix C, E/Table 7 and L/N; author project page acceptance statement. **Claim assessment:** 20 tasks/100 instances, fixed Claude Sonnet 4.6 solver at temperature 0 with up to 100 turns, and deterministic outcome verifiers are supported; GPT-5-mini judges lower-level quality/trajectory dimensions. Table 2 has No Skill 10.17%, human-authored 74.50%, generated averages 27.33–31.08%: generated skills improve over no-skill, but lag human priors. Appendix E repeats solving the seed instance three times and reports generated-method SD 13.47–17.32 points; it is not independent rerunning of skill acquisition. §5.2 finds seed and held-out instance accuracy comparable/slightly better held-out, explicitly arguing against seed overfitting in this experiment. Appendix C’s prescriptiveness explanation is case-study evidence, not a general causal law. §5.4 self-feedback drift is a four-round Productivity Tools/Sonnet 4.6 analysis.

### P17 · SkillEvolBench: Benchmarking the Evolution from Episodic Experience to Procedural Skills

**Citation:** Lei, Yingtie; Wan, Zhongwei; Zhang, Jiankun; Alam, Samiul; Zhong, Zixuan; Huang, Peizhou; Wang, Xin; Zhang, Jingxuan; Zhou, Donghao; Hsieh, Yunta; Dou, Zhihao; Shen, Hui; Xu, Yan; Dimitriadis, Dimitrios; Zhang, Tuo; Zhang, Mi. *SkillEvolBench: Benchmarking the Evolution from Episodic Experience to Procedural Skills*. arXiv preprint, 2026. arXiv:2605.24117. **Bibliography: verified.** [Primary route](https://arxiv.org/html/2605.24117).

**Identity/access:** Sixteen authors, title, 2026 and arXiv:2605.24117 match. Only a preprint identity was established.

**Reading scope:** arXiv:2605.24117v1, §§3–5, especially §4.4 and §§5.3–5.4, Figures 3–5. **Claim assessment:** Acquisition precedes a frozen skill library deployment test on context shift, adversarial shortcut and composition tasks. Ten model configurations/three harnesses show unstable transfer and frequent raw-trajectory superiority, with individual positive exceptions. The “lossy abstraction bottleneck” is the authors’ interpretation of controlled comparisons, not an identified universal mechanism; increasing update frequency or library capacity does not consistently help.

### P18 · SkillGenBench: Benchmarking Skill Generation Pipelines for LLM Agents

**Citation:** Zhou, Yifan; Zhang, Zhentao; Cheng, Ziming; Zhang, Shuo; Lan, Qizhen; Chen, Zhangquan; Yang, Zhi; Xu, Qianyu; Chen, Ronghao; Wang, Huacan; Hu, Sen. *SkillGenBench: Benchmarking Skill Generation Pipelines for LLM Agents*. arXiv preprint, 2026. arXiv:2605.18693. **Bibliography: verified.** [Primary route](https://arxiv.org/html/2605.18693).

**Identity/access:** Eleven-author fulltext header writes Qianyu Xu; abstract metadata incorrectly concatenates QianyuXu. The report’s Xu, Qianyu is correct. Title/year/arXiv match.

**Reading scope:** arXiv:2605.18693v1, §§3–4, Table 2, Appendix A.3/Table 4, B and E. **Claim assessment:** Task-conditioned and task-agnostic hidden-downstream generation, fixed harnesses/pinned environments and execution-based checks are supported. Main outcome is pass@3 across 187 tasks under 1,800 seconds per instance; this is not single-attempt accuracy. Appendix B fixes downstream execution to MiniMax-2.5 through Claude Code CLI 2.1.85 / claude-agent-sdk 0.1.64 in Docker, without GPU requests, temperature 0 and 16,384 max output tokens. Appendix A.3 bootstraps tasks 2,000 times for 95% CIs (about ±5 points), and explicitly says most method differences are not distinguishable at this scale. Task bootstrap does not measure independent acquisition-run variance. Diagnostics can include judge-based signals.

### P19 · PromptBridge: Cross-Model Prompt Transfer for Large Language Models

**Citation:** Wang, Yaxuan; Liu, Quan; Wang, Zhenting; Li, Zichao; Wei, Wei; Liu, Yang; Bao, Yujia. *PromptBridge: Cross-Model Prompt Transfer for Large Language Models*. arXiv preprint, 2025. arXiv:2512.01420. **Bibliography: verified.** [Primary route](https://arxiv.org/html/2512.01420).

**Identity/access:** Seven authors, title, 2025 and arXiv:2512.01420 match. Preprint status retained.

**Reading scope:** arXiv:2512.01420v1, §§3,5–6, Table 1 and §5.2 baseline details. **Claim assessment:** Model drifting and learned cross-model prompt mapping are supported; comparisons cover specific coding/agent tasks and models. Source-to-target direct transfer is not guaranteed to worsen absolute performance: Table 1 has gains when switching to stronger target models. Prompts optimized on sampled test-benchmark questions (starred baselines, §5.2) are not clean hidden-task portability baselines. Report the scoped result rather than a universal prompt-incompatibility claim.

### P20 · Do Advanced Language Models Eliminate the Need for Prompt Engineering in Software Engineering?

**Citation:** Wang, Guoqing; Sun, Zeyu; Gong, Zhihao; Ye, Sixiang; Chen, Yizhou; Zhao, Yifan; Liang, Qingyuan; Hao, Dan. *Do Advanced Language Models Eliminate the Need for Prompt Engineering in Software Engineering?*. ACM Transactions on Software Engineering and Methodology (2026); inspected arXiv v1 (2024), 2026. DOI 10.1145/3771933. arXiv:2411.02093. **Bibliography: verified.** [Primary route](https://arxiv.org/html/2411.02093).

**Identity/access:** Eight authors/title match the preprint. ACM Transactions on Software Engineering and Methodology, 2026, DOI 10.1145/3771933 verified from indexed publisher metadata; publisher fulltext returns 403. Do not label the 2024 arXiv body as the read 2026 version of record.

**Reading scope:** arXiv:2411.02093v1, §§3–6, Tables 2–4; ACM DOI publisher indexed metadata. **Claim assessment:** Eleven prompting approaches on GPT-4o/o1-mini and diminishing or negative effects of several methods are supported; §4 repeats each approach three times. CoT’s 94.1 versus 93.9 on o1-mini code generation is not significant (reported p>0.10). Execution feedback can help; some translation methods use original test cases, which limits treating their outcomes as independent verification. This is not evidence that newer models generally need no instructions.

### P21 · p1: Better Prompt Optimization with Fewer Prompts

**Citation:** Zhaolin Gao; Yu (Sid) Wang; Bo Liu; Thorsten Joachims; Kianté Brantley; Wen Sun. *p1: Better Prompt Optimization with Fewer Prompts*. arXiv preprint v2, 2026. arXiv:2604.08801. **Bibliography: verified.** [Primary route](https://arxiv.org/html/2604.08801).

**Identity/access:** Six people: Zhaolin Gao; Yu (Sid) Wang; Bo Liu; Thorsten Joachims; Kianté Brantley; Wen Sun. The arXiv HTML citation tags split Yu and Wang into separate authors; the visible primary author header resolves this parser defect. The report’s bibliography is correct; its BibTeX Wang, Yu is an abbreviated form.

**Reading scope:** arXiv:2604.08801v2, §3.1–§3.3 and §7; fulltext author header. **Claim assessment:** Within-prompt response noise can dominate between-prompt differences; heterogeneous examples can dilute the prompt-selection signal. The paper distinguishes instruction following from complex reasoning. This is evidence about prompt learnability, not direct proof that all prompt optimization overfits.

### P22 · Judging LLM-as-a-Judge with MT-Bench and Chatbot Arena

**Citation:** Zheng, Lianmin; Chiang, Wei-Lin; Sheng, Ying; Zhuang, Siyuan; Wu, Zhanghao; Zhuang, Yonghao; Lin, Zi; Li, Zhuohan; Li, Dacheng; Xing, Eric P.; Zhang, Hao; Gonzalez, Joseph E.; Stoica, Ion. *Judging LLM-as-a-Judge with MT-Bench and Chatbot Arena*. NeurIPS 36, Datasets and Benchmarks, 2023. DOI 10.52202/075280-2020. **Bibliography: verified.** [Primary route](https://proceedings.neurips.cc/paper_files/paper/2023/hash/91f18a1287b398d378ef22505bf41832-Abstract-Datasets_and_Benchmarks.html).

**Identity/access:** Thirteen authors, NeurIPS 36 (2023), title and DOI 10.52202/075280-2020 match publisher metadata.

**Reading scope:** NeurIPS 2023 PDF, §3 biases and §4.2/Table 4 agreement; landing-page metadata. **Claim assessment:** GPT-4 agreement above 80% with human preferences in the studied setting and position/verbosity/self-enhancement biases are supported together. Agreement is scoped to these comparisons; it is not universal judge calibration or accuracy on scientific claims.

### P23 · Large Language Models are not Fair Evaluators

**Citation:** Wang, Peiyi; Li, Lei; Chen, Liang; Cai, Zefan; Zhu, Dawei; Lin, Binghuai; Cao, Yunbo; Kong, Lingpeng; Liu, Qi; Liu, Tianyu; Sui, Zhifang. *Large Language Models are not Fair Evaluators*. ACL 2024:9440–9450, 2024. DOI 10.18653/v1/2024.acl-long.511. **Bibliography: verified.** [Primary route](https://aclanthology.org/2024.acl-long.511/).

**Identity/access:** Eleven authors, title, ACL 2024 pages 9440–9450 and DOI 10.18653/v1/2024.acl-long.511 match.

**Reading scope:** ACL 2024 PDF, abstract, §2/Table 2 and calibration methods/results. **Claim assessment:** Order reversal changes pairwise outcomes. Table 2 gives ChatGPT-as-evaluator, Vicuna-13B versus ChatGPT, 2.5% versus 82.5% depending on position, 66/80 conflicting cases. The abstract also describes beating ChatGPT on 66/80. Distinguish that selected-order demonstration from an order-balanced estimate of model quality.

### P24 · LLM Evaluators Recognize and Favor Their Own Generations

**Citation:** Panickssery, Arjun; Bowman, Samuel R.; Feng, Shi. *LLM Evaluators Recognize and Favor Their Own Generations*. NeurIPS 37, 2024. DOI 10.52202/079017-2197. arXiv:2404.13076. **Bibliography: verified.** [Primary route](https://arxiv.org/html/2404.13076).

**Identity/access:** Arjun Panickssery; Samuel R. Bowman; Shi Feng; NeurIPS 37 (2024), title and DOI 10.52202/079017-2197 match.

**Reading scope:** arXiv:2404.13076v1, §§2–3 and §5; NeurIPS 2024 publisher metadata/PDF. **Claim assessment:** Self-recognition and self-preference and their association in controlled fine-tuning are supported. The paper’s experiments do not show that every LM or every same-family judge always prefers its own answers; independence is a methodological concern, not a binary property established by model branding.

### P25 · ReproEvalCard: A Reporting Standard for Reproducible Evaluation of LLM Pipelines

**Citation:** Pattnayak, Priyaranjan; Bhatia, Apoorv. *ReproEvalCard: A Reporting Standard for Reproducible Evaluation of LLM Pipelines*. ACL 2026, Volume 2: Short Papers:238–249, 2026. DOI 10.18653/v1/2026.acl-short.22. **Bibliography: verified.** [Primary route](https://aclanthology.org/2026.acl-short.22/).

**Identity/access:** Priyaranjan Pattnayak and Apoorv Bhatia; ACL 2026 Short Papers:238–249; DOI 10.18653/v1/2026.acl-short.22 match. This recent source was directly retrieved, not dismissed as future-dated.

**Reading scope:** ACL 2026 PDF, §§3–5, Appendix A coding rubric and corpus lists/tables. **Claim assessment:** The paper reports an audit of 55 pipeline papers (2022–2025), missing randomness controls 75% and intermediate traces 61%; these are availability/reporting rates under its rubric, not rerun failure rates or a random census of all LLM papers. §5 proposes a reporting card for prompts, judge configuration, retrieval snapshots, execution details and intermediate artifacts. Treat it as a published proposal, not a mandatory or universally adopted standard.

### P26 · PROV-O: The PROV Ontology

**Citation:** Timothy Lebo; Satya Sahoo; Deborah McGuinness. *PROV-O: The PROV Ontology*. W3C Recommendation, 30 April 2013, 2013. **Bibliography: corrected.** [Primary route](https://www.w3.org/TR/prov-o/).

**Identity/access:** 30 April 2013 Recommendation identity is correct. Bibliographic roles need precision: Timothy Lebo, Satya Sahoo and Deborah McGuinness are editors; the other seven named people are contributors. Preserve those roles rather than flattening everyone into an undifferentiated author list.

**Reading scope:** W3C Recommendation header, §2 starting-point terms and §3 cross-reference for Entity/Activity/Agent and attribution/derivation. **Claim assessment:** Entity/Activity/Agent modeling and provenance links are supported. Mapping a learned skill, extraction run and responsible actors onto those classes is the report’s design inference. Neither a required human approval gate nor a scientific validity rule follows from PROV-O.

### P27 · Packaging research artefacts with RO-Crate

**Citation:** Soiland-Reyes, Stian; Sefton, Peter; Crosas, Mercè; Castro, Leyla Jael; Coppens, Frederik; Fernández, José M.; Garijo, Daniel; Grüning, Björn; La Rosa, Marco; Leo, Simone; Ó Carragáin, Eoghan; Portier, Marc; Trisovic, Ana; RO-Crate Community; Groth, Paul; Goble, Carole. *Packaging research artefacts with RO-Crate*. Data Science 5(2):97–138, 2022. DOI 10.3233/DS-210053. **Bibliography: verified.** [Primary route](https://arxiv.org/abs/2108.06503).

**Identity/access:** The 16 credited authors/community, title, Data Science 5(2):97–138 (2022), DOI 10.3233/DS-210053 match. Publisher DOI returns 403 and arXiv HTML 404; the author’s PDF supplies primary content. Do not add Silvio Peroni as an author from a publisher search-title artifact.

**Reading scope:** author-hosted public paper PDF, abstract, §§1–2, especially §§2.2–2.3; arXiv:2108.06503 metadata. **Claim assessment:** RO-Crate packages research data/artifacts with contextual machine-readable metadata, using JSON-LD and schema.org. It supports reproducibility/exchange but does not require publishing private trajectories or establish an approval policy. The inspected author PDF is a proof version, not claimed to be a freshly read publisher typeset version.

### P28 · Recording provenance of workflow runs with RO-Crate

**Citation:** Leo, Simone; Crusoe, Michael R.; Rodríguez-Navas, Laura; Sirvent, Raül; Kanitz, Alexander; De Geest, Paul; Wittner, Rudolf; Pireddu, Luca; Garijo, Daniel; Fernández, José M.; Colonnelli, Iacopo; Gallo, Matej; Ohta, Tazro; Suetake, Hirotaka; Capella-Gutierrez, Salvador; de Wit, Renske; Kinoshita, Bruno P.; Soiland-Reyes, Stian. *Recording provenance of workflow runs with RO-Crate*. PLOS ONE 19:e0309210, 2024. DOI 10.1371/journal.pone.0309210. arXiv:2312.07852. **Bibliography: verified.** [Primary route](https://arxiv.org/html/2312.07852).

**Identity/access:** Eighteen authors/title match; PLOS ONE 19, e0309210 (10 September 2024), DOI 10.1371/journal.pone.0309210.

**Reading scope:** PLOS ONE publisher fulltext, abstract, profiles section and W3C PROV comparison; arXiv:2312.07852v2 §§2 and 5.2. **Claim assessment:** Process Run, Workflow Run and Provenance Run profiles represent increasing execution detail, including inputs, outputs and software. §5.2 explicitly relates the approach to W3C PROV while explaining different emphases. Metadata packaging is not proof of workflow reproducibility or authorization.

### P29 · WebProtégé: A Collaborative Ontology Editor and Knowledge Acquisition Tool for the Web

**Citation:** Tudorache, Tania; Nyulas, Csongor; Noy, Natalya F.; Musen, Mark A. *WebProtégé: A Collaborative Ontology Editor and Knowledge Acquisition Tool for the Web*. Semantic Web 4(1):89–99, 2013. DOI 10.3233/SW-2012-0057. **Bibliography: verified.** [Primary route](https://pmc.ncbi.nlm.nih.gov/articles/PMC3691821/).

**Identity/access:** Tania Tudorache; Csongor Nyulas; Natalya F. Noy; Mark A. Musen. Semantic Web 4(1):89–99 (2013), DOI 10.3233/SW-2012-0057. Publisher route 403; public author manuscript read via PMC.

**Reading scope:** author manuscript in PMC3691821, §3.2 Collaboration Support, §4 Architecture and §6 Discussion. **Claim assessment:** Change tracking, discussion/notes, access controls and collaborative ontology work are supported. These features do not show that every change requires prior human approval or validate the proposed skill lifecycle. The report’s patch/PR analogy is an inference.

### P30 · Regulation (EU) 2016/679 of the European Parliament and of the Council of 27 April 2016 on the protection of natural persons with regard to the processing of personal data and on the free movement of such data, and repealing Directive 95/46/EC (General Data Protection Regulation)

**Citation:** European Parliament; Council of the European Union. *Regulation (EU) 2016/679 of the European Parliament and of the Council of 27 April 2016 on the protection of natural persons with regard to the processing of personal data and on the free movement of such data, and repealing Directive 95/46/EC (General Data Protection Regulation)*. Official Journal of the European Union L119 (4 May 2016):1–88, 2016. **Bibliography: verified.** [Primary route](https://eur-lex.europa.eu/eli/reg/2016/679/oj).

**Identity/access:** European Parliament and Council, Regulation (EU) 2016/679 of 27 April 2016, OJ L119, 4 May 2016:1–88. Identity verified from official indexed record; no successful direct law fulltext access is claimed.

**Reading scope:** EUR-Lex primary indexed excerpts for Art.5/6, Recital 26 and Art.35; live HTML/PDF attempts blocked; EDPB P31/P32 quote and interpret further provisions. **Claim assessment:** Identity is clear, but the full cited law was not readable through the live EUR-Lex routes (202 empty or JavaScript challenge). Therefore the complete Art.5/6/9/13/14/25/32/35/89 checklist is not directly reverified against the law in this audit. P31/P32 independently support lawfulness, consent, compatibility and safeguards in their named sections. Ordinary pseudonymisation is not anonymity; actual applicability also requires material/territorial scope and exceptions. Do not convert source access failure into a legal contradiction.

### P31 · Guidelines 05/2020 on consent under Regulation 2016/679

**Citation:** European Data Protection Board. *Guidelines 05/2020 on consent under Regulation 2016/679*. EDPB Guidelines 05/2020 v1.1, adopted 4 May 2020, 2020. **Bibliography: verified.** [Primary route](https://www.edpb.europa.eu/documents/guideline/guidelines-052020-on-consent-under-regulation-2016679_en).

**Identity/access:** European Data Protection Board; Guidelines 05/2020 on consent under Regulation 2016/679, version 1.1, adopted 4 May 2020. Official landing and actual guidelines PDF retrieved; the separate 2026 summary is not substituted for the 2020 text.

**Reading scope:** EDPB official Guidelines 05/2020 PDF, §2, §§3.1–3.4, §5.1–5.2 and §7.2. **Claim assessment:** Consent must be freely given, specific, informed and unambiguous; demonstrability and withdrawal conditions are supported. §3.1.1 explains power imbalance. Consent is one legal basis, not a universal requirement for every research data use. Ethical participation agreement is distinct from GDPR legal consent.

### P32 · Guidelines 1/2026 on processing of personal data for scientific research purposes

**Citation:** European Data Protection Board. *Guidelines 1/2026 on processing of personal data for scientific research purposes*. EDPB Guidelines 1/2026 v1, adopted for public consultation 15 April 2026, 2026. **Bibliography: verified.** [Primary route](https://www.edpb.europa.eu/public-consultations/guidelines-12026-on-processing-of-personal-data-for-scientific-research_en).

**Identity/access:** EDPB title/year/date and v1 public-consultation status match. This is guidance, not binding legislation. The exact PDF resides under /system/files/2026-05/ despite its April adoption date.

**Reading scope:** EDPB Guidelines 1/2026 v1 PDF, cover, executive summary, §§2–4 (especially 3.1.1 and 4.1.3), and §8.3–8.5; official consultation page. **Claim assessment:** Adopted-for-public-consultation version dated 15 April 2026; page gives feedback 16 April–25 June. Presumed compatible scientific reuse still requires a lawful basis and, where applicable, Art.9 conditions; safeguards include minimisation, anonymisation/pseudonymisation, oversight and secure processing. §4.1.3 directly distinguishes research participation consent from GDPR consent. The consulted page being closed does not prove no later final version exists; final consolidated status was not established.

### P33 · Opinion 2/2017 on data processing at work – WP249

**Citation:** Article 29 Data Protection Working Party. *Opinion 2/2017 on data processing at work – WP249*. Article 29 Working Party Opinion 2/2017, WP249, 8 June 2017, 2017. **Bibliography: verified.** [Primary route](https://ec.europa.eu/newsroom/article29/item-detail.cfm?item_id=610169).

**Identity/access:** Article 29 Data Protection Working Party; Opinion 2/2017 on data processing at work, WP249, adopted 8 June 2017. Landing page and official document/45631 retrieved.

**Reading scope:** Article 29 Working Party WP249 official PDF, §§1,3.2 and 6.2–6.5. **Claim assessment:** Employment power imbalance makes freely given consent exceptional, with refusal needing no adverse consequences. Legitimate interests or contract may sometimes apply subject to necessity and proportionality; this does not authorize all employee telemetry. The report’s warning against treating opt-in as a universal solution is a defensible inference.

### P34 · A Preliminary Opinion on data protection and scientific research

**Citation:** European Data Protection Supervisor. *A Preliminary Opinion on data protection and scientific research*. European Data Protection Supervisor preliminary opinion, 6 January 2020, 2020. **Bibliography: verified.** [Primary route](https://www.edps.europa.eu/sites/default/files/publication/20-01-06_opinion_research_en.pdf).

**Identity/access:** European Data Protection Supervisor; A Preliminary Opinion on data protection and scientific research; 6 January 2020. Real official document; inaccessible fulltext is an access limitation, not an unresolved identity.

**Reading scope:** official EDPS indexed title/date and limited indexed introduction/§7.3 excerpts only; all attempted original PDF/landing routes returned 403. **Claim assessment:** Identity is verified, but no complete opinion PDF was read. Its own detailed passage on ethical versus GDPR consent is therefore not passage-verified here. That distinction is directly supported instead by P32 §4.1.3 and P31 §7.2. Do not cite this audit as a full reading of the opinion.

## Claim ledger

Line numbers refer to the byte-preserved supplied report (and matching repository capture). Exact passages, original P citation ranges, supplemental evidence and every evaluation-table component are retained in JSON. “Qualified” includes defensible synthesis/recommendations that must not be promoted to measured facts; “not verifiable” records a check attempted without adequate access, not a finding of falsehood.

| Claim / report line | Outcome | Exact primary section, scope and correction |
|---|---|---|
| C-R2-L007 / 7 | qualified | P1 §3; P2 §5; P11 §4; P12 §3; P15 v1 §4; P16 §4–5; P17 §5; P18 §4. Bounded improvements and failures coexist. No paper establishes a universal monotonic law; the umbrella conclusion is a synthesis, not itself a measurement. |
| C-R2-L009 / 9 | supported | P15 v1 §4.1.1/§4.1.4; P16 §4.2, §5 and Appendix C; P17 §5.3. Negative self-generated means and task-level regressions, human/generated gaps and frozen-transfer failures are reported; positive exceptions are retained. |
| C-R2-L011 / 11 | qualified | P17 §4.4/§5.3; P18 §3.2/§4. Nonparametric artifact adaptation with bounded benefits is a defensible synthesis. Freezing is a strong transfer-test design, not the only legitimate evaluation of online adaptation. |
| C-R2-L015 / 15 | supported | P1 §§2–3 and Table 2; P14 v1 §§3–5/Tables 1–3. Mechanisms, cross-task/agent tests and ablations match. ProcMEM must be version-pinned; its acceptance gate is empirical rather than a deployment guarantee. |
| C-R2-L017 / 17 | supported | P2 §4; P3 §3; P4 §2. Distinguish cross-task insight retrieval, same-task retry reflection, and within-output refinement. The shared-organization distinction is the report’s inference. |
| C-R2-L019 / 19 | qualified | P12 §§2–3 plus published abstract; P13 §2. AWM’s relative gains and generalization tests are supported, but baseline representation and online WebArena acquisition must be explicit; graph optimization mechanism is supported. |
| C-R2-L021 / 21 | supported | P5 §3; P6 §2 and §3.2/results; P7 §2/§4. Candidate scoring, textual edits/search and score-history optimization are supported. Up to 31% is a paper-specific headline, not a percentage-point guarantee. |
| C-R2-L023 / 23 | qualified | P8 §3–5 and PMLR abstract; P11 §3–4/Tables 1–2. Mechanisms and aggregate gains are supported, with GRPO winning AIME in Table 1 and cross-model transfer succeeding in Table 2. Preserve these exceptions. |
| C-R2-L025 / 25 | qualified | P9 §5–6/Table 2 supports joint search and reported headline but uses both single- and multi-stage programs, five runs and dataset exceptions; “13 percentage points” is stronger than the abstract’s “13% accuracy” without a named comparator. P10 has a 2025 Nature version, so preprint-only status is contradicted. |
| C-R2-L027 / 27 | qualified | P1 §2; P2 §4; P3 §3; P9 §3–4; P13 §2; P14 §3. Artifact-location taxonomy is useful synthesis. P1–P14 do not all learn weights; GRPO is a comparator, so the weights category should be labeled contextual. |
| C-R2-L031 / 31 | qualified | P8 §4/Table 1 explicitly uses held-out tests. Therefore training fitness must not imply training-only reporting. P17 §4.4 and P18 §3.2 support separate generation/deployment regimes; the stronger transfer-evidence judgment is methodological inference. |
| C-R2-L035 / 35 | qualified | P1 §3.1–3.3, Tables 1–2 and Appendix B.4. Three trials and ± values are present. Environmental item/distance metrics are distinct from GPT-4 self-verification in acquisition. Minecraft scope and new-world transfer are supported. |
| C-R2-L036 / 36 | contradicted | P2 §5.1 explicitly gives four-fold validation with means and standard errors; replace the report’s noncommittal variance cell. §4 supports train/test separation and §5.1 supports benchmark outcomes. Four folds are not four independent acquisition runs. |
| C-R2-L037 / 37 | qualified | P3 §3–4 supports episodic reflection, retry evaluation and mixed internal/external feedback. The “humane signals” wording describes framework flexibility; this audit did not establish human feedback as a measured condition for each experiment. No uniform repeated-optimizer-seed protocol was established. |
| C-R2-L038 / 38 | qualified | P6 §3.2 reports three experimental trials, 50 dev/150 test and binary F1 max-pooled over final beam. The report underspecifies this protocol; label-based scoring alone is not assurance against final candidate selection on test scores. Overfitting risk remains an inference. |
| C-R2-L039 / 39 | qualified | P8 §§3–4/Table 1 and Appendix I support train fitness plus held-out evaluation, including pre-created half splits. The vague uncertainty claim was not established as a paper-wide absence. Label-based arithmetic outcomes do not generalize to all human evaluation conditions. |
| C-R2-L040 / 40 | contradicted | P9 §5.2 and Table 2 explicitly use five runs and Wilcoxon tests; the report’s variance cell omits a central reported design feature. §5.1 has train/dev/test counts and exceptions, and final metrics are task-specific. Generic selection-overfitting is a risk inference. |
| C-R2-L041 / 41 | qualified | P10 v1 §2–3 and §5 supports textual-graph feedback and task-specific evaluation. Preprint-only status is contradicted by the Nature publication. The absence of a universal seed protocol is not evidence of no uncertainty reporting. |
| C-R2-L042 / 42 | qualified | P11 §4 explicitly separates train/validation/test; Tables 1–2 compare optimizers and budgets. Scorers are task-specific; no independent-optimizer-run CI was established in the inspected main tables. OOD limitation is reasonable but must retain the positive cross-model experiment. |
| C-R2-L043 / 43 | qualified | P12 §2 and §3 distinguish offline/online and benchmark shifts; WebArena only uses online induction. Functional final checks do not make acquisition feedback independent or prove order invariance. “No central variance” is not a verified paper-wide absence. |
| C-R2-L044 / 44 | qualified | P14 v1 §5.1–5.3: ALFWorld/TextArena, returns/reuse metrics, 50 episodes/setting and ablations. Mechanism and scoped tests supported. Averaging episodes is not repeated independent library optimization. Pin the ProcMEM v1 title. |
| C-R2-L045 / 45 | contradicted | P15 v1 §3.3 and Appendix E.1/E.2: self-generated tested on five/seven configurations, bootstrap 95% CIs with 1,000 resamples, five-run estimates and ten-run subset validation. Replace the report’s claim that uncertainty is mainly model/task spread. Deterministic verifier and negative transfer are supported. |
| C-R2-L046 / 46 | qualified | P16 §3–4, Appendix E/Table 7, L and N. Fixed solver and verifier outcomes supported; lower-level GPT-5-mini judges are separate. Three repetitions and SD 13–17 points apply to solver runs on representative seed instances, not independent skill learning. Main evaluation is single-trial, and the full aggregate includes seed plus held-out instances. |
| C-R2-L047 / 47 | qualified | P17 §4.4 and §5 support frozen context-shift/shortcut/composition tests and bounded negative results. Ten model configurations do not substitute for repeated independent acquisition seeds. The paper retains positive local/model-specific exceptions. |
| C-R2-L048 / 48 | qualified | P18 §3.2–3.4, §4.1 and Appendix A.3. The primary outcome is pass@3, not single-shot pass rate; 2,000 task-bootstrap resamples give CIs. This assesses task sampling uncertainty rather than independent skill-generation variance. Auxiliary diagnostics can use LM judges. |
| C-R2-L050 / 50 | qualified | P17 §4.4; P18 §3.2/Appendix A.3; P25 §5. The proposed evaluation chain is methodological synthesis. No cited paper empirically proves that the entire combined checklist is necessary/sufficient for all procedural systems. |
| C-R2-L052 / 52 | qualified | P22 §3; P23 §2; P24 §2–3; P25 §3–5. Judge biases/reporting gaps support caution. Best-of-many-run selection correction and hierarchical uncertainty are reasonable recommendations, but were not independently validated as a complete statistical protocol by this citation bundle. |
| C-R2-L054 / 54 | supported | P25 abstract, §3 selection/coding and §4.1: 55 papers from 2022–2025, reported missing randomness controls 75% and intermediate traces 61%. These are rubric-based reporting rates, not failed rerun rates. |
| C-R2-L058 / 58 | qualified | P6 §2; P8 §3–4; P21 §3. Adaptive search and response-noise dominance/heterogeneous-data dilution are supported. The general overfitting statement is a risk inference; P16 §5.2 supplies contrary local evidence (no worse seed-to-held-out performance) and should be added. |
| C-R2-L060 / 60 | qualified | P15 v1 §4.1.1/Table 1 and §4.1.4: +16.2 mean, +13.6–23.3 by configuration, −1.3 self-generated mean, −5.6 Codex/GPT-5.2 and +1.4 Opus 4.6. Self-generated uses only five configurations. Negative tasks are 16/84 evaluated, not 16/86 catalogued. These are v1-only numbers. |
| C-R2-L062 / 62 | qualified | P17 §5.3/Figure 4: raw-trajectory superiority is frequent, with positive exceptions. Lossy abstraction is the authors’ interpretation supported by comparisons; not all alternative causal explanations are ruled out. |
| C-R2-L064 / 64 | qualified | P3 §4; P4 §3; P24 §2–3 support bounded self-feedback gains and recognition/preference association. Independent final verification is an inference from bias evidence, not a universal effect of same-family models. P16 §5.4 provides directly relevant self-feedback drift evidence in one task/model setting. |
| C-R2-L066 / 66 | supported | P22 §3 and §4.2/Table 4: >80% agreement coexists with documented biases. P23 §2/Table 2: 66/80 order-conflicting queries and position-selected wins in the illustrative ChatGPT/Vicuna setting. Balanced quality rankings must not be equated with that adversarial placement result. |
| C-R2-L068 / 68 | qualified | P12 published abstract/§3; P17 §4–5. AWM’s 8.9–14 absolute-point improvements and SkillEvolBench failures are benchmark-specific transfer evidence. Neither is a longitudinal measurement of production environment drift. |
| C-R2-L070 / 70 | qualified | P19 §3 formalizes model drifting; §5/Table 1 supports gains from adaptation on specified tasks. Source-to-stronger-model transfer can improve absolute accuracy, so target-prompt optimality and absolute source-model degradation must be distinguished; no global optimum is empirically certified. |
| C-R2-L072 / 72 | qualified | P20 §§3–4/Tables 2–4: eleven methods, GPT-4o/o1-mini, three runs. Reduced/negative benefit and positive execution-feedback cases are supported. CoT code-generation difference on o1-mini is not significant (p>0.10). ACM 2026 publication metadata is indexed; inspected experimental body is 2024 arXiv v1. |
| C-R2-L074 / 74 | qualified | P16 §5, Appendix C/Figure 6: model/task-dependent rankings and hardcoding case study support scoped sensitivity, not universal larger-model harm. Version-recording/revalidation is a governance recommendation. Add P11 §4/Table 2 and P1 Appendix B.5 positive portability counterevidence. |
| C-R2-L078 / 78 | qualified | P29 §3.2/§4 supports history/discussion/access control. It does not establish a universal prior-approval rule or a validated LLM skill release protocol. The patch/PR analogy and “only afterwards shared” lifecycle are proposals, not measurements in WebProtégé. |
| C-R2-L080 / 80 | qualified | P26 §2 and §3 define Entity/Activity/Agent and provenance links. Proposed skill/run/actor mapping is an inference; approval and scientific validity policy are outside the vocabulary’s scope. |
| C-R2-L082 / 82 | qualified | P27 §2; P28 §2/§5.2; P25 §5 support metadata packaging/execution provenance/reporting. The exact proposed skill evidence package, reviewer record and publication policy are synthesis. Use source trajectory identifiers or protected references when full logs cannot be shared. |
| C-R2-L084 / 84 | qualified | P15 §4; P17 §5; P26 §2; P28 §2; P29 §3.2. Negative transfer justifies validation as a design inference. No cited standard mandates the entire draft/reviewed/approved/deprecated lifecycle or bans automatic replacement in all contexts. |
| C-R2-L086 / 86 | not verifiable | P30 direct EUR-Lex HTML/PDF inaccessible (202/JavaScript challenge); only indexed official excerpts available. Detailed article-by-article list is not freshly verified against the full law. P31 §2–3 and P32 §§2–4/8 support core lawfulness/consent/safeguard principles, but do not silently substitute for checking every cited article. Applicability needs scope/exceptions. |
| C-R2-L088 / 88 | supported | P32 §§3.1.1 and 4 explicitly separate research-purpose compatibility from lawfulness and special-category conditions; P31 §2 identifies consent as only one basis. The extraction purpose is not a new legal basis. No claim that every reuse requires a new consent is warranted. |
| C-R2-L090 / 90 | qualified | P32 cover, §§3.1.1,4,8.3–8.5 and official consultation page support date/status, compatibility, lawful basis and safeguards. Feedback closed 25 June; the consulted page’s continued existence does not establish absence of a later final adoption. Final consolidated status remains unestablished. |
| C-R2-L092 / 92 | supported | P31 §§2–3 and 5.2 supports consent criteria/withdrawal; P33 §§1 and 6.2 supports employee imbalance and exceptional free consent. Practical warning against universal opt-in is an inference; other lawful bases remain context-dependent. |
| C-R2-L094 / 94 | qualified | Directly supported by P32 §4.1.3 (research participation consent versus GDPR consent) and P31 §7.2. P34 detailed passage could not be read (403), so original P30–P34 broad citation bundle is insufficient as a passage-specific reference. Narrow the citation to the directly inspected sections. |
| C-R2-L096 / 96 | qualified | P32 §8.3 and §4.1, P31 §2, and official P30 indexed Recital 26 distinguish pseudonymisation from anonymity. Whether any actual skill identifies a person is contextual. A privacy/memorisation check is a proposed control, not an empirically validated skill-screening method established by these sources. |
| C-R2-L100 / 100 | qualified | P1 §2; P2 §4; P9 §3–4; P14 §3 and P17 §4 distinguish adaptation artifacts. The proposed versioned held-out claim template is the report’s recommended reporting form, not a measured requirement common to all source papers. |
| C-R2-L102 / 102 | qualified | P25 §5 proposes a reporting standard; its abstract/§4 reports 75%/61% missing artifacts. It does not show every three-run improvement claim is false, and “requires” means within this proposed card, not a binding cross-field mandate. |
| C-R2-L104 / 104 | qualified | P22 §3; P23 calibration methods; P24 §2–3; P25 §5 support reporting judge/version/prompt/settings and order calibration. The complete minimum checklist is synthesis; independence and human calibration remain task-specific. |
| C-R2-L110 / 110 | qualified | P1 §2; P2 §4; P9 §3–4; P13 §2; P14 §3 support naming the modified artifact. The recommendation is inferential, not a proven reporting intervention. |
| C-R2-L111 / 111 | qualified | P17 §4.4 and P18 §3.2 support separating acquisition from frozen/hidden deployment. The additional three-way selection/test protocol is a sensible proposal, explicitly implemented in P11 §4 and P9 §5 rather than demonstrated by every cited benchmark. |
| C-R2-L112 / 112 | qualified | P12 §2 online/offline and P17 §4.4 support freeze-before-transfer-evaluation. Online memory updating is still a valid adaptation target if order and feedback are reported; freezing should not be mislabeled universal. |
| C-R2-L113 / 113 | qualified | P16 Appendix E/Table 7 repeats solver execution, not full optimization/skill acquisition. Thus its SD cannot be cited as measured optimizer-run variance. P25 supports reporting randomness; P9 §5.2 independently provides a five-optimizer-run example. Keep recommendation but correct its stated empirical basis. |
| C-R2-L114 / 114 | qualified | P18 Appendix A.3 supplies task bootstrap CIs; P15 v1 Appendix E supplies bootstrap CIs and negative tasks. These do not by themselves validate every proposed hierarchical uncertainty method or measure acquisition-run variability. |
| C-R2-L115 / 115 | qualified | P15 v1 compares curated/self-generated/no-skill; P17 §4–5 adds raw trajectories and curated starts. These controls isolate different questions; recommending all when appropriate is synthesis rather than evidence all controls were present in each paper. |
| C-R2-L116 / 116 | qualified | P11 §2/§4 and Tables 1–2 treat rollout budgets explicitly. Matching or reporting token/tool/cost budgets is reasonable; equal rollouts do not guarantee equal dollar/token cost, and the report’s full budget checklist is an extension. |
| C-R2-L117 / 117 | qualified | P22 §3/§4; P23 §2/calibration; P24 §2–3 document biases. Independent final scoring and calibration are sensible recommendations, not a guarantee that a different model family removes bias. |
| C-R2-L118 / 118 | supported | P15 v1 §4.1.4 and Appendix task tables show positive aggregate gains alongside 16/84 negative task deltas. Reporting both is a direct, well-grounded descriptive recommendation. |
| C-R2-L119 / 119 | qualified | P12 §3; P17 §5; P19 §5 provide distinct task/domain/model comparisons. Report scope separately and add P11 §4/Table 2 positive cross-model portability. Benchmark shift evidence should not be called actual longitudinal environment drift. |
| C-R2-L120 / 120 | qualified | P16 Appendix C; P19 §5; P20 §4 support interaction-specific sensitivity. Documentation/revalidation after a model upgrade is a proposed policy; P1 Appendix B.5 and P11 Table 2 show that upgrades/transfers can also preserve or improve behavior. |
| C-R2-L121 / 121 | qualified | P26 §2–3; P27 §2; P28 §2; P29 §3.2 support provenance and collaborative history. They do not prescribe human approval status for learned skills. The proposed status/provenance requirement must remain a report recommendation. |
| C-R2-L122 / 122 | qualified | P31 §2–5; P32 §§3–4/8; P33 §6 substantiate lawful processing and safeguards. P30’s complete article checklist and P34 full opinion were not accessible; report the limitation and keep legal, ethical and proposed publication controls distinct. |
| C-R2-L124 / 124 | qualified | P15–P18 empirical scopes and P22–P29 evaluation/provenance guidance support caution. The full multi-run/frozen/test/baseline/transfer/provenance package is a defensible recommended design, not a theorem or demonstrated necessary-and-sufficient condition for “self-improvement”. |

### Unsupported propositions, separately tracked

These are the unsupported readings or promotions to avoid. Several original statements are reasonable recommendations once their empirical attribution is corrected. This is not a list of fabricated sources.

- **C-R2-L025:** TextGrad should still be treated as only a preprint in a late-2026 literature-status review. Nature version published 19 March 2025; preserving a preprint reading scope does not erase publication.
- **C-R2-L031:** PromptBreeder is evidence of reporting optimization fitness without held-out evaluation. Its §4 and Table 1 explicitly describe held-out testing and pre-created half splits.
- **C-R2-L036:** ExpeL central variance reporting is too unspecified to name. §5.1 explicitly gives four-fold means/standard errors.
- **C-R2-L040:** MIPRO central design lacks a clear repeated-run/statistical protocol. §5.2/Table 2 give five runs and Wilcoxon tests.
- **C-R2-L045:** SkillsBench uncertainty is essentially only cross-task/model spread. Appendix E.1/E.2 gives bootstrap CIs and a ten-run validation subset.
- **C-R2-L078:** WebProtégé establishes that a human approval gate precedes every shared change. Collaboration/history/discussion are documented; a universal mandatory adoption gate is not.
- **C-R2-L086:** Every enumerated GDPR article has been freshly passage-verified by this audit. Live EUR-Lex original law unavailable; direct law reading not completed. Supported agency guidance is separately scoped.
- **C-R2-L090:** A surviving consultation page proves no final EDPB 1/2026 version exists. Only consulted v1 status and feedback dates established; absence of a final version was not proved.
- **C-R2-L113:** SkillLearnBench’s 13–17-point SD measures independent acquisition/optimizer-run variation. Appendix E repeats solver execution on seed instances.
- **C-R2-L121:** PROV-O/RO-Crate standards require the proposed skill approval lifecycle. The standards model provenance/packaging; release governance is the report’s proposal.

## Synthesis material

### Takeaway

The report’s cautious conclusion survives: explicit procedural artifacts can improve benchmark performance, but universal, monotonic self-improvement is not established. The evidence supports distinguishing acquisition, artifact selection, deployment and runtime feedback. Freezing is particularly informative for claims of reusable transfer; online adaptation requires its own declared protocol. [GEPA §4](https://arxiv.org/html/2507.19457v2#S4), [SkillEvolBench §4–5](https://arxiv.org/html/2605.24117v1#S4).

### Cited findings

- **Keep both benefits and failures.** SkillsBench v1 has curated mean +16.2 points but 16/84 negative task deltas; self-generated skills average −1.3 across the five evaluated configurations. SkillLearnBench generated averages 27.33–31.08% exceed no-skill 10.17% but lag human-authored 74.50%; this benchmark selects skill-dependent tasks and is not an ecosystem-wide effect estimate. [SkillsBench v1 §3–4](https://arxiv.org/html/2602.12670v1#S4), [SkillLearnBench Table 2](https://arxiv.org/html/2604.20087v1#S4).
- **Do not conflate sources of uncertainty.** Voyager reports three-trial outcomes; ExpeL four-fold standard errors; ProTeGi three trials and final-beam max-pooling; MIPRO five runs and Wilcoxon tests; SkillsBench bootstrap CIs and ten-run validation subset. SkillLearnBench Appendix E repeats solver execution; SkillGenBench bootstraps tasks for pass@3. Those are different estimands. [Voyager Tables 1–2](https://arxiv.org/html/2305.16291v2#S3), [ExpeL §5.1](https://arxiv.org/html/2308.10144v3#S5), [ProTeGi §3.2](https://aclanthology.org/2023.emnlp-main.494.pdf), [MIPRO §5.2](https://aclanthology.org/2024.emnlp-main.525.pdf), [SkillsBench Appendix E](https://arxiv.org/html/2602.12670v1), [SkillLearnBench Appendix E](https://arxiv.org/html/2604.20087v1), [SkillGenBench Appendix A.3](https://arxiv.org/html/2605.18693v1).
- **Retain counterevidence to blanket model-fragility claims.** Voyager Appendix B.5 reports similar GPT-4-0314/0613 performance. GEPA’s Qwen-optimized prompt gives +9 points on GPT-4.1 Mini without target optimization, while GRPO beats GEPA on AIME in the Qwen comparison. Model portability is conditional, with positive and negative cases. [Voyager Appendix B.5](https://arxiv.org/html/2305.16291v2), [GEPA Tables 1–2](https://arxiv.org/html/2507.19457v2#S4).
- **Do not treat every failure as overfitting.** SkillLearnBench §5.2 explicitly reports comparable or better held-out versus seed performance, and interprets failures as incomplete task-logic capture. Its drift experiment concerns four rounds on Productivity Tools with Sonnet 4.6; the stronger-model hardcoding explanation is case-study evidence. [SkillLearnBench §5/Appendix C](https://arxiv.org/html/2604.20087v1#S5).
- **Use actual null/statistical limits.** Wang et al. report no significant o1-mini code-generation CoT improvement (94.1 versus 93.9, p>0.10). SkillGenBench’s approximately ±5-point task-bootstrap CIs leave most method differences indistinguishable; repeated solver trials and task bootstrap do not establish variance over independent learned libraries. [Software-engineering study §4](https://arxiv.org/html/2411.02093v1#S4), [SkillGenBench Appendix A.3](https://arxiv.org/html/2605.18693v1).
- **Keep method and governance evidence separate.** PROV-O defines provenance concepts, RO-Crate packages metadata, Workflow Run RO-Crate models executions, and WebProtégé documents collaboration/history. A draft/reviewed/approved/deprecated skill lifecycle is a proposed governance design, not a standard-mandated or empirically validated adoption pipeline. [PROV-O §2](https://www.w3.org/TR/prov-o/#starting-points), [RO-Crate paper](https://dgarijo.com/papers/ro_crate_data_science.pdf), [Workflow Run RO-Crate §2/§5.2](https://doi.org/10.1371/journal.pone.0309210), [WebProtégé §3.2](https://pmc.ncbi.nlm.nih.gov/articles/PMC3691821/).
- **Use the inspected legal guidance with its status intact.** EDPB 1/2026 consulted v1 distinguishes compatible research purposes from lawfulness, and §4.1.3 distinguishes research participation consent from GDPR consent. WP249 explains why employment consent is exceptional. These sources do not create a new blanket legal basis for extracting skills from employee logs. [EDPB consulted v1](https://www.edpb.europa.eu/system/files/2026-05/edpb_guidelines_202601_scientificresearch_en.pdf), [WP249 §6.2](https://ec.europa.eu/newsroom/article29/redirection/document/45631).
- **Reporting evidence is real but scoped.** ReproEvalCard’s 55-paper audit gives 75% missing randomness controls and 61% missing traces under its availability rubric. It motivates a reporting proposal, not proof that these percentages apply to all papers or that all affected experiments fail reproduction. [ReproEvalCard §3–5](https://aclanthology.org/2026.acl-short.22.pdf).

### Inferences for an integrator

A defensible new study should name the changed artifact and its version, separate learning/selection/final evaluation where the research question permits, compare no-artifact and raw-experience controls, report both acquisition-run and solver-run uncertainty, disclose selection over final candidates, retain null results, and test the intended transfer scope. This is an audit recommendation grounded in the specific protocols above; it is not adopted DMW architecture or a proven sufficient recipe. The same applies to recording the skill author/consumer model versions and proposing review/rollback controls.

Bibliographic integration should preserve version lineage: Voyager 2023 preprint → TMLR 2024; TextGrad 2024 seven-author preprint → Nature 2025 eight-author renamed publication; ProcMEM v1 → Skill-Pro v3; SkillsBench v1 40 authors and old experiment → v4 expanded list/revised experiment. Never combine one revision’s author count with another’s results. Reflexion’s proceedings and arXiv author lists also differ. Source-component reuse is mandatory before assigning any NEW ID.

### Gaps and limits

- The complete original GDPR law and EDPS 2020 opinion could not be retrieved through the checked official routes. Identity and limited official indexed excerpts are established; full passage checks remain open. Narrow consent claims to the successfully inspected EDPB sections until those originals can be read.
- The EDPB consultation page and v1 PDF do not establish whether a final consolidated version has since been adopted. Do not state that v1 is current final guidance.
- Nature metadata/abstract and ACM indexed metadata establish publication status; their paywalled/blocked full versions were not read. Experimental checks rely on explicitly named public preprints. No institutional login or private content was used.
- These sources do not experimentally validate learned procedural knowledge governance in a collaborative scientific organization. The standards/tools provide adjacent mechanisms; the proposed skill lifecycle remains an inference.
- No hardware, pricing, token, rollout or throughput claim about DMW is established. Numeric results above are software benchmark results scoped to the named models, datasets, metrics and versions, with the paper’s reported harness/episode/trial limits; they were not independently rerun.
- No owned container or Docker resource was created. Raw public captures and retrieval cache are retained in ignored corpus for the integrator’s planned evidence reuse; reclaimed duplicate capture space: 3,490,340 bytes. Four redundant PDF/text pairs were removed after byte equality checks; one copy of each remains. No build outputs were created.
