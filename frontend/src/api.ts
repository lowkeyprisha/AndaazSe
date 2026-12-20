export type Source = {
  id: string;
  start: number;
  end: number;
  text: string;
  translation?: string;
  kind: "speech" | "frame";
};
export type Item = {
  name: string;
  quantity: string;
  status: "observed" | "confirmed" | "estimated" | "unknown";
  refs: string[];
  question: string;
};
export type Step = {
  instruction: string;
  cue: string;
  refs: string[];
  ingredients: number[];
};
export type Recipe = {
  findings?: {
    target: "ingredient" | "step";
    index: number;
    issue: "unsupported" | "contradiction" | "ambiguous";
    question: string;
    refs: string[];
  }[];
  title: string;
  ingredients: Item[];
  steps: Step[];
  evidence: Source[];
  version: number;
};
export type Job = {
  id: string;
  status: string;
  title: string;
  error?: string;
  retry?: boolean;
  media?: string;
  recipe?: Recipe;
  updated: number;
};
export const config: { api: string; client?: string; region?: string } =
  import.meta.env.DEV
    ? { api: "/api" }
    : await fetch("/config.json")
        .then((r) => r.json())
        .catch(() => ({ api: "/api" }));
export async function login(email: string, password: string, session?: string) {
  const body = session
    ? {
        ChallengeName: "NEW_PASSWORD_REQUIRED",
        Session: session,
        ChallengeResponses: {
          USERNAME: sessionStorage.challengeName || email,
          NEW_PASSWORD: password,
        },
      }
    : {
        AuthFlow: "USER_PASSWORD_AUTH",
        AuthParameters: { USERNAME: email, PASSWORD: password },
      };
  const response = await fetch(
    "https://cognito-idp." + config.region + ".amazonaws.com/",
    {
      method: "POST",
      headers: {
        "content-type": "application/x-amz-json-1.1",
        "X-Amz-Target":
          "AWSCognitoIdentityProviderService." +
          (session ? "RespondToAuthChallenge" : "InitiateAuth"),
      },
      body: JSON.stringify({ ...body, ClientId: config.client }),
    },
  );
  const result = await response.json();
  if (!response.ok)
    throw Error(result.message || "Check your email and password.");
  if (result.ChallengeName === "NEW_PASSWORD_REQUIRED") {
    sessionStorage.challengeName =
      result.ChallengeParameters?.USER_ID_FOR_SRP ||
      result.ChallengeParameters?.USERNAME ||
      email;
    return result.Session;
  }
  if (!result.AuthenticationResult) throw Error("Login challenge unavailable.");
  sessionStorage.token = result.AuthenticationResult.IdToken;
  location.reload();
}
export async function api(path = "", method = "GET", data?: unknown) {
  const response = await fetch(config.api + "/jobs" + path, {
    method,
    headers: {
      "Content-Type": "application/json",
      ...(config.client
        ? { Authorization: "Bearer " + sessionStorage.token }
        : {}),
    },
    body: JSON.stringify(data),
  }).catch(() => {
    throw Error("Cannot reach the recipe server. Check your connection.");
  });
  if (response.status === 401) {
    sessionStorage.removeItem("token");
    location.reload();
  }
  const payload = await response.json().catch(() => ({}));
  if (!response.ok)
    throw Error(
      typeof payload.detail === "string"
        ? payload.detail
        : "Recipe server unavailable. Start the API or try again later.",
    );
  return payload;
}
export const sample: Recipe = {
  title: "Dadi’s Gajar Ka Halwa",
  version: 1,
  evidence: [],
  ingredients: [
    "Carrots",
    "Full-fat milk",
    "Ghee",
    "Sugar",
    "Ground cardamom",
    "Chopped nuts",
  ].map((name, i) => ({
    name,
    quantity: ["500 g", "2 cups", "One spoonful", "¼ cup", "¼ tsp", "2 tbsp"][
      i
    ],
    status: i === 2 ? "estimated" : "observed",
    question: i === 2 ? "What size was the spoon?" : "",
    refs: [],
  })),
  steps: [
    {
      instruction: "Peel and coarsely grate the carrots.",
      cue: "Aim for long, thin strands.",
      ingredients: [0],
      refs: [],
    },
    {
      instruction:
        "Simmer the carrots in milk over medium heat, stirring often.",
      cue: "The carrots should be tender and the pan nearly dry.",
      ingredients: [0, 1],
      refs: [],
    },
    {
      instruction: "Stir in the ghee and sugar. Cook gently, scraping the pan.",
      cue: "Look for glossy strands that pull away from the sides.",
      ingredients: [2, 3],
      refs: [],
    },
    {
      instruction: "Fold in the cardamom and finish with nuts. Serve warm.",
      cue: "",
      ingredients: [4, 5],
      refs: [],
    },
  ],
};
