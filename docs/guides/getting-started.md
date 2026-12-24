# Getting started

## 1. Create an account

Sign up with an email and password, or with Google or GitHub where the server has them
configured. If the server is invitation-only you'll need an invitation link. See
[sign-in and accounts](authentication.md).

## 2. Count tokens

Open **Text Optimization** (or **Prompt Optimization** for instructions you send to a
model), paste or type text, or upload a .txt, .md, .docx or .pdf file. Choose a model.
The count updates as you type, with:

- the number of tokens and how it was counted (*exact*, or *reported by the provider*);
- the tokens drawn over the text;
- the words that cost the most tokens, and phrases that repeat.

Claude models are counted by Anthropic, so the text is sent to Anthropic only when you
choose a Claude model, and only if the server or your workspace has an Anthropic key.

## 3. Optimize

Pick a [level](optimization-levels.md) and press **Optimize**. The Optimized pane shows the
result with every edit marked. Select an edit to see why it was suggested, how many tokens
it saves and whether its checks passed; accept or reject it. **Accept all**, **Reject all**,
**Reset**, **Undo** and **Redo** work on the whole set. The token count and the
[meaning checks](verification.md) are recomputed after every decision.

To let Claude propose a rewrite as well, turn on **Claude rewrite** (this needs an
Anthropic key; you can add your own in Settings → Provider keys). The better result is
selected for you, and you can switch.

## 4. Save, compare and organise

- **Save** keeps the original and the result, recounted by the server, in **History**.
- **Compare models** shows the count and input cost of the original and the result for
  several models, each with its own tokenizer.
- **Saved Projects** group results. Saved results are kept until you delete them, or for
  the period you choose in Settings → Privacy.

## 5. Use it from code

Create a key in **Developer API** and follow the [API tutorial](api-tutorial.md).

## Getting help

Use **Send feedback** in the sidebar, rate a result under its optimized text, or see the
Support page. Errors show a reference you can quote.
