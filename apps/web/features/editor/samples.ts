import type { OptimizationMode } from "./store";

/**
 * Example inputs for first-time users, labelled as samples in the UI. They are
 * inputs only: every count and edit shown for them is computed live.
 */
export const SAMPLES: Record<OptimizationMode, string> = {
  text:
    "Hi team, I just wanted to let you know that, due to the fact that the vendor is going to be late, " +
    "we are in the process of moving the launch to 14 May 2026. In order to make sure that nothing is missed, " +
    "please take a look at the checklist at this point in time and let me know if you have any questions. " +
    "Do not change the pricing page until Priya Shah confirms the final numbers.",
  prompt:
    "Can you please help me write a short summary of the article below? It is very important that you " +
    "make sure that the summary is no more than 100 words, and please do not include any personal opinions. " +
    "If the article mentions a date, you should always keep the date exactly as written. " +
    "Respond only in JSON with the keys \"title\" and \"summary\".\n\nArticle:\n{article_text}",
};
