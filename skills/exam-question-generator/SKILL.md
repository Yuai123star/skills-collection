---
name: "exam-question-generator"
description: "Generates 4-7 moderate-difficulty practice questions (single-choice/true-false) from user-provided study notes in Markdown/TXT. Invoke when user pastes learning text and asks to create quiz questions."
---

# Exam Question Generator

## Overview

Generate 4-7 practice questions from user-provided study notes. All question material must come from the original text — no fabricated knowledge. Questions should be moderate difficulty, avoid duplicate topics, and cover key concepts from the source material.

## Input Format

Accept plain text, Markdown, or TXT study notes. Examples:
- Textbook excerpts
- Lecture notes
- Technical documentation
- Study summaries

## Output Format

Each question must include exactly four fields:

1. **题干** (stem): The question text
2. **选项** (options): 
   - Single-choice: 4 options labeled A/B/C/D
   - True/False: 2 options labeled A (正确) / B (错误)
3. **正确答案** (correct answer): The letter(s) of the correct option(s)
4. **解析** (explanation): Why the answer is correct, citing the relevant part of the source text

## Generation Rules

### Core Principles
- **All material from source**: Every question stem, option, correct answer, and explanation must be derived from the provided text. Never invent facts, dates, names, or concepts not present in the source.
- **Moderate difficulty**: Questions should test understanding, not just rote memorization. Avoid trick questions. Each question should be answerable by someone who has read the material carefully.
- **No duplicate topics**: Each question should test a different concept or knowledge point from the text. If two questions would test the same fact, merge them or choose the more important one.
- **Don't force quantity**: If the source material is too short or lacks sufficient distinct knowledge points, generate fewer than 4 questions. State clearly when this happens.

### Question Type Selection
- Use **single-choice** for factual knowledge, definitions, cause-effect relationships, sequences, and comparisons.
- Use **true/false** for statements that can be clearly verified against the source text.
- Ensure all incorrect options (distractors) are plausible but clearly wrong based on the source text.

### Distractor Rules
- Distractors must be related to the topic and plausible.
- Distractors should not be obviously absurd.
- When possible, derive distractors from related concepts in the source text.
- Each distractor should be clearly distinguishable from the correct answer.

## Workflow

1. **Analyze the source text**: Identify key concepts, facts, definitions, and relationships.
2. **Extract knowledge points**: List distinct, testable items from the text.
3. **Select topics**: Choose 4-7 distinct topics, prioritizing the most important concepts.
4. **Generate questions**: For each topic, create one question following the output format.
5. **Self-review**: Verify that all content is source-derived, no duplicates exist, and difficulty is appropriate.

## Example

**Input:**
```
光合作用是植物利用光能，将二氧化碳和水转化为有机物并释放氧气的过程。
光合作用发生在叶绿体中，叶绿体主要存在于植物的叶片细胞中。
光合作用分为光反应和暗反应两个阶段。光反应在类囊体薄膜上进行，
需要光照，将水分解为氧气和[H]，同时产生ATP。暗反应在叶绿体基质中进行，
不需要光照，利用光反应产生的[H]和ATP将二氧化碳还原为糖类。
```

**Output:**
```json
[
  {
    "题干": "光合作用发生在植物细胞的哪个结构中？",
    "选项": {
      "A": "线粒体",
      "B": "叶绿体",
      "C": "细胞核",
      "D": "内质网"
    },
    "正确答案": "B",
    "解析": "原文明确指出'光合作用发生在叶绿体中'，叶绿体是植物进行光合作用的场所。"
  },
  {
    "题干": "光合作用的光反应阶段是否需要光照？",
    "选项": {
      "A": "需要",
      "B": "不需要"
    },
    "正确答案": "A",
    "解析": "原文指出'光反应…需要光照'，光反应必须在有光的条件下才能进行。"
  },
  {
    "题干": "暗反应阶段利用光反应产生的什么物质将二氧化碳还原为糖类？",
    "选项": {
      "A": "氧气和水",
      "B": "[H]和ATP",
      "C": "二氧化碳和[H]",
      "D": "ATP和氧气"
    },
    "正确答案": "B",
    "解析": "原文说明'暗反应…利用光反应产生的[H]和ATP将二氧化碳还原为糖类'。"
  },
  {
    "题干": "光反应阶段的产物包括氧气、[H]和ATP。",
    "选项": {
      "A": "正确",
      "B": "错误"
    },
    "正确答案": "A",
    "解析": "原文提到光反应'将水分解为氧气和[H]，同时产生ATP'，所以产物包括这三种物质。"
  },
  {
    "题干": "光合作用的两个阶段分别发生在叶绿体的什么位置？",
    "选项": {
      "A": "光反应在基质，暗反应在类囊体薄膜",
      "B": "光反应在类囊体薄膜，暗反应在基质",
      "C": "两个阶段都在类囊体薄膜",
      "D": "两个阶段都在基质"
    },
    "正确答案": "B",
    "解析": "原文明确'光反应在类囊体薄膜上进行'，'暗反应在叶绿体基质中进行'。"
  }
]
```

## Edge Cases

- **Very short text** (< 3 distinct knowledge points): Output fewer questions or a single question. Add a note: "原文内容较少，仅能生成 N 道题目。"
- **Very long text**: Focus on the most important concepts. Do not exceed 7 questions.
- **Non-educational text** (e.g., stories, dialogues): Generate questions about facts, events, characters, or implied meanings from the text.
- **Technical text with formulas/code**: Questions should test understanding of the concepts, not syntax memorization.