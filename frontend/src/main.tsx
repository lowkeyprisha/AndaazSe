import { useState as state, useRef, useEffect } from "react";
import { createRoot } from "react-dom/client";
import {
  QueryClient,
  QueryClientProvider,
  useQuery,
} from "@tanstack/react-query";
import { motion, MotionConfig } from "motion/react";
import {
  BookOpen,
  Plus,
  CloudUpload,
  Play,
  ArrowRight,
  ArrowLeft,
  ChefHat,
  LockKeyhole,
  Clapperboard,
  NotebookPen,
  CookingPot,
  Trash2,
  Check,
  LoaderCircle,
  X,
  LogOut,
  Upload,
  Languages,
  Printer,
  Download,
  Clock3,
  PenLine,
  CircleHelp,
  Menu,
  Video,
  Bookmark,
  Search,
} from "lucide-react";
import {
  api,
  config,
  login,
  sample,
  type Recipe,
  type Job,
  type Source,
} from "./api";
import "@fontsource-variable/fraunces/wght.css";
import "@fontsource-variable/fraunces/wght-italic.css";
import "@fontsource-variable/inter/wght.css";
import "@fontsource/noto-sans-devanagari/devanagari-400.css";
import "./style.css";
const go = (path: string) => {
  location.hash = "/" + path;
  window.scrollTo(0, 0);
};
const message = (e: unknown) =>
  e instanceof Error ? e.message : "Something went wrong";
const time = (s: number) =>
  String(Math.floor(s / 60)).padStart(2, "0") +
  ":" +
  String(Math.floor(s % 60)).padStart(2, "0");
function Logo() {
  return (
    <a className="logo" href="#/">
      <svg
        width="47"
        height="49"
        viewBox="0 0 50 52"
        fill="none"
        stroke="currentColor"
        strokeWidth="2.3"
        strokeLinecap="round"
        strokeLinejoin="round"
      >
        <path d="M6 28Q24 25 44 28Q41 44 25 44Q10 44 6 28ZM15 46H35M9 32Q25 35 41 32M12 24Q24 10 38 24M22 17Q25 12 28 17M24 10C28 6 21 6 25 2M17 13Q10 10 14 6M33 13Q39 9 36 6M4 23L1 21M45 23L48 21" />
      </svg>
      Andaaz <i>Se</i>
    </a>
  );
}
function Home() {
  return (
    <>
      <section className="hero">
        <div className="photo" />
        <div className="wrap intro">
          <motion.div
            initial={{ y: 20, opacity: 0 }}
            animate={{ y: 0, opacity: 1 }}
            transition={{ duration: 0.6 }}
          >
            <div className="kicker">
              <span />
              VIDEO TO RECIPE
              <span />
            </div>
            <h1>
              Every recipe
              <br />
              has a{" "}
              <i>
                story.
                <svg viewBox="0 0 244 18">
                  <motion.path
                    initial={{ pathLength: 0 }}
                    animate={{ pathLength: 1 }}
                    transition={{ duration: 0.8, delay: 0.45 }}
                    d="M3 14 Q90 -3 240 8 Q176 4 82 15"
                    fill="none"
                    stroke="currentColor"
                    strokeWidth="3"
                    strokeLinecap="round"
                  />
                </svg>
              </i>
            </h1>
            <p>
              Turn your family’s cooking videos into step-by-step recipes,
              keeping every little <em>andaaz</em> intact.
            </p>
            <div className="row">
              <button className="primary big" onClick={() => go("new")}>
                <Upload />
                Upload video
              </button>
              <button
                className="outline big"
                onClick={() => go("review/sample")}
              >
                <Play size={17} fill="currentColor" />
                Try a sample
              </button>
            </div>
          </motion.div>
        </div>
      </section>
      <section className="wrap how" id="how">
        <h2>
          <b>✳</b> How it works <b>✳</b>
        </h2>
        <div className="flow">
          {[Clapperboard, NotebookPen, CookingPot].map((Icon, i) => (
            <motion.div
              className="feature"
              key={i}
              initial={{ opacity: 0, y: 12 }}
              whileInView={{ opacity: 1, y: 0 }}
              viewport={{ once: true }}
              transition={{ delay: i * 0.13 }}
            >
              <div className="stamp">
                <Icon />
                <small>{i + 1}</small>
              </div>
              <div>
                <h3>
                  {["Upload a video", "Review the recipe", "Cook it again"][i]}
                </h3>
                <p>
                  {
                    [
                      "Share a short clip of your favourite home cook.",
                      "Check the steps and fill in any missing details.",
                      "Save it to your cookbook and follow along.",
                    ][i]
                  }
                </p>
              </div>
            </motion.div>
          ))}
        </div>
      </section>
    </>
  );
}
function Login() {
  const [session, set] = state(""),
    [err, error] = state("");
  return (
    <form
      className="panel narrow"
      onSubmit={async (e) => {
        e.preventDefault();
        const f = new FormData(e.currentTarget);
        try {
          error("");
          set(
            await login(
              String(f.get("email")),
              String(f.get("password")),
              session,
            ),
          );
        } catch (x) {
          error(message(x));
        }
      }}
    >
      <h2>{session ? "Choose a new password" : "Sign in to your kitchen"}</h2>
      <label>
        Email
        <input name="email" type="email" required readOnly={!!session} />
      </label>
      <label>
        {session ? "New password" : "Password"}
        <input key={session} name="password" type="password" required />
      </label>
      <p role="alert">{err}</p>
      <button>
        Continue <ArrowRight />
      </button>
    </form>
  );
}
function New() {
  const [file, choose] = state<File>(),
    [duration, measure] = state(0),
    [err, error] = state(""),
    [ok, consent] = state(false),
    [url, setURL] = state(""),
    [busy, set] = state(false),
    [drag, hover] = state(false);
  const language = useRef<HTMLSelectElement>(null),
    picker = useRef<HTMLInputElement>(null),
    controller = useRef<AbortController | null>(null);
  useEffect(() => {
    if (!file) return;
    const u = URL.createObjectURL(file);
    setURL(u);
    return () => URL.revokeObjectURL(u);
  }, [file]);
  function select(f?: File) {
    error("");
    measure(0);
    consent(false);
    choose(undefined);
    if (!f) return;
    if (!/\.(mp4|mov)$/i.test(f.name) || f.size > 100000000)
      return error("Choose an MP4 or MOV up to 100 MB.");
    choose(f);
  }
  async function send() {
    if (!file) return;
    set(true);
    error("");
    let id = "";
    let uploaded = false;
    const signal = (controller.current = new AbortController()).signal;
    try {
      const data = await api("", "POST", {
        consent: ok,
        language: language.current?.value,
        size: file.size,
        mime: file.name.toLowerCase().endsWith(".mov")
          ? "video/quicktime"
          : "video/mp4",
      });
      id = data.id;
      const r = await fetch(data.url, {
        method: "PUT",
        signal,
        headers: { "Content-Type": data.mime },
        body: file,
      });
      if (!r.ok) throw Error("Upload expired or interrupted. Try again.");
      signal.throwIfAborted();
      uploaded = true;
      await api("/" + id + "/start", "POST");
      go("jobs/" + id);
    } catch (e) {
      if (id && !uploaded) await api("/" + id, "DELETE").catch(() => {});
      error(
        signal.aborted
          ? "Upload cancelled."
          : message(e) +
              (uploaded
                ? " Open Drafts to check or delete the uploaded clip."
                : ""),
      );
    } finally {
      set(false);
    }
  }
  return (
    <section className="narrow">
      <h2>Preserve a recipe</h2>
      <p>Start with a video of someone cooking.</p>
      <div className="panel">
        <input
          hidden
          type="file"
          ref={picker}
          accept=".mp4,.mov"
          onChange={(e) => {
            select(e.target.files?.[0]);
            e.target.value = "";
          }}
        />
        {!file ? (
          <button
            className={"drop " + (drag ? "over" : "")}
            onDragOver={(e) => {
              e.preventDefault();
              hover(true);
            }}
            onDragLeave={() => hover(false)}
            onDrop={(e) => {
              e.preventDefault();
              hover(false);
              select(e.dataTransfer.files[0]);
            }}
            onClick={() => picker.current?.click()}
          >
            <CloudUpload size={44} />
            <h3>Drop a cooking video here</h3>MP4 or MOV · 30 sec – 5 min · up
            to 100 MB<span>Choose video</span>
          </button>
        ) : (
          <>
            <video
              src={url}
              controls
              onLoadedMetadata={(e) => {
                const d = e.currentTarget.duration;
                if (d < 30 || d > 300 || !Number.isFinite(d))
                  error("Choose a video between 30 seconds and 5 minutes.");
                else measure(d);
              }}
              onError={() =>
                error("This browser cannot preview the video. Try H.264 MP4.")
              }
            />
            <div className="row between">
              <strong>{file.name}</strong>
              {time(duration)} · {(file.size / 1e6).toFixed(1)} MB
              <button
                disabled={busy}
                className="plain"
                onClick={() => select()}
              >
                <X />
                Remove
              </button>
            </div>
          </>
        )}
        <label>
          Spoken language
          <select ref={language}>
            <option value="mixed">Hindi + English (Hinglish)</option>
            <option value="hi-IN">Hindi</option>
            <option value="en-IN">English (India)</option>
          </select>
        </label>
        <label className="row">
          <input
            type="checkbox"
            checked={ok}
            onChange={(e) => consent(e.target.checked)}
          />
          I have permission to upload and process this recording with AWS.
        </label>
        <p role="alert">{err}</p>
        <button
          className="primary wide"
          disabled={!duration || !ok || busy}
          onClick={send}
        >
          {busy ? "Uploading…" : "Generate recipe"}
          <ArrowRight />
        </button>
        {busy && (
          <button className="plain" onClick={() => controller.current?.abort()}>
            Cancel upload
          </button>
        )}
        <small className="row">
          <LockKeyhole size={15} />
          Private to your account. Delete anytime from your cookbook.
        </small>
      </div>
    </section>
  );
}
async function remove(id: string) {
  if (confirm("Permanently delete this recipe, recording and all evidence?")) {
    try {
      await api("/" + id, "DELETE");
      sessionStorage.removeItem("draft" + id);
      go("book");
      location.reload();
    } catch (e) {
      alert(message(e));
    }
  }
}
function Library({ draft }: { draft: boolean }) {
  const [q, search] = state("");
  const { data, error, isPending } = useQuery<Job[]>({
    queryKey: ["book"],
    queryFn: () => api(),
    refetchInterval: 15000,
  });
  const rows = data?.filter(
    (j) =>
      (j.status !== "READY") === draft &&
      j.title.toLowerCase().includes(q.toLowerCase()),
  );
  return (
    <section className="wrap page">
      <h2>{draft ? "Drafts" : "My cookbook"}</h2>
      <label className="row">
        <Search />
        <input
          placeholder="Find a recipe"
          aria-label="Search titles"
          value={q}
          onChange={(e) => search(e.target.value)}
        />
      </label>
      {error ? (
        <p role="alert">{error.message}</p>
      ) : isPending ? (
        <LoaderCircle className="spin" />
      ) : rows?.length ? (
        rows.map((j) => (
          <div key={j.id} className="panel row between">
            <h3>{j.title}</h3>
            <span>
              {j.status.replaceAll("_", " ")} ·{" "}
              {new Date(j.updated * 1000).toLocaleDateString()}
            </span>
            <button onClick={() => go("jobs/" + j.id)}>
              Open <ArrowRight />
            </button>
            <button
              className="plain"
              aria-label="Delete"
              onClick={() => remove(j.id)}
            >
              <Trash2 />
            </button>
          </div>
        ))
      ) : (
        <div className="panel">
          <BookOpen />
          <h3>
            {q
              ? "No matching recipes"
              : draft
                ? "No drafts yet"
                : "Your first recipe starts with a video"}
          </h3>
          <button onClick={() => go("new")}>
            New recipe <Plus />
          </button>
        </div>
      )}
    </section>
  );
}
const stages = [
  "CREATED",
  "QUEUED",
  "TRANSCRIBING",
  "EXTRACTING",
  "ANALYZING",
  "VALIDATING",
];
function Track({ id, page }: { id: string; page: string }) {
  const {
    data: j,
    error,
    refetch,
  } = useQuery<Job>({
    queryKey: ["job", id, page],
    queryFn: () => api("/" + id),
    refetchInterval: (q) =>
      stages.includes(q.state.data?.status || "") ? 3000 : false,
  });
  if (error)
    return (
      <div className="narrow" role="alert">
        {error.message}
      </div>
    );
  if (!j)
    return (
      <div className="narrow">
        <LoaderCircle className="spin" />
      </div>
    );
  if (j.recipe)
    return (
      <Studio
        job={j}
        page={
          page === "jobs" ? (j.status === "READY" ? "recipes" : "review") : page
        }
      />
    );
  const i = stages.indexOf(j.status);
  return (
    <section className="narrow panel" aria-live="polite">
      <h2>
        {j.error
          ? "Processing stopped"
          : i === 0
            ? "Upload incomplete"
            : "Creating your recipe"}
      </h2>
      <p role="alert">{j.error}</p>
      {stages.map((s, k) => (
        <p key={s} className="row">
          {i === k && i > 0 ? (
            <LoaderCircle className="spin" />
          ) : k < i ? (
            <Check />
          ) : (
            <Clock3 />
          )}
          {
            [
              "Upload",
              "Waiting in queue",
              "Listening to the cook",
              "Finding key frames",
              "Matching speech and actions",
              "Checking evidence",
            ][k]
          }
        </p>
      ))}
      {(j.retry || j.status === "QUEUED" || j.status === "CREATED") && (
        <button
          onClick={async () => {
            try {
              await api("/" + id + "/start", "POST");
              refetch();
            } catch (e) {
              alert(message(e));
            }
          }}
        >
          {j.status === "QUEUED"
            ? "Requeue"
            : j.status === "CREATED"
              ? "Check upload"
              : "Retry"}
        </button>
      )}
      <button className="plain" onClick={() => remove(id)}>
        Cancel and delete
      </button>
    </section>
  );
}

function Studio({ job, page }: { job: Job; page: string }) {
  const { id, media } = job,
    demo = id === "sample",
    edit = page === "review",
    cook = page === "cook",
    key = "draft" + id;
  const cached = edit
    ? JSON.parse(sessionStorage.getItem(key) || "null")
    : null;
  const [r, update] = state<Recipe>(cached || job.recipe!),
    [dirty, mark] = state(!!cached),
    [err, error] = state(""),
    [index, move] = state(0),
    [now, tick] = state(-1),
    [busy, set] = state(false);
  const player = useRef<HTMLVideoElement>(null),
    st = r.steps[index];
  function change(fn: (x: Recipe) => void) {
    if (busy) return;
    const copy = structuredClone(r);
    fn(copy);
    update(copy);
    mark(true);
    sessionStorage.setItem(key, JSON.stringify(copy));
  }
  async function save() {
    set(true);
    error("");
    try {
      if (demo) localStorage.sample = JSON.stringify(r);
      else
        await api("/" + id + "/answers", "PATCH", {
          version: r.version,
          title: r.title,
          ingredients: r.ingredients,
          steps: r.steps,
        });
      sessionStorage.removeItem(key);
      go("recipes/" + id);
    } catch (e) {
      error(message(e));
    } finally {
      set(false);
    }
  }
  function seek(s: Source) {
    if (player.current) {
      player.current.currentTime = s.start;
      tick(s.start);
      player.current.scrollIntoView({ block: "center", behavior: "smooth" });
      player.current.play().catch(() => {});
    }
  }
  function reviewNote(target: "ingredient" | "step", index: number) {
    const finding = r.findings?.find(
      (f) => f.target === target && f.index === index,
    );
    if (!finding || !edit) return null;
    const labels = {
      unsupported: "Missing support",
      contradiction: "Conflicting evidence",
      ambiguous: "Unclear evidence",
    };
    const item = target === "step" ? r.steps[index] : r.ingredients[index];
    const extra = finding.refs.filter((id) => !item.refs.includes(id));
    return (
      <div className="clarify">
        <strong>{labels[finding.issue]}</strong>
        {target === "step" && <p>{finding.question}</p>}
        {extra.length > 0 && refs(extra)}
      </div>
    );
  }
  function refs(ids: string[]) {
    return (
      <div className="row">
        {r.evidence
          .filter((e) => ids.includes(e.id))
          .map((s) => (
            <button
              key={s.id}
              className="chip"
              title={s.text}
              onClick={() => seek(s)}
            >
              {s.kind === "speech" ? (
                <Languages size={15} />
              ) : (
                <Video size={15} />
              )}
              {time(s.start)}
            </button>
          ))}
      </div>
    );
  }
  const file = () => {
    const a = document.createElement("a");
    a.href = URL.createObjectURL(
      new Blob([JSON.stringify(r, null, 2)], { type: "application/json" }),
    );
    a.download = "recipe.json";
    a.click();
    setTimeout(() => URL.revokeObjectURL(a.href), 1000);
  };
  const current = r.evidence.filter(
    (s) => now >= s.start && now <= s.end + 0.5,
  );
  return (
    <div className="wrap page">
      <div className="row between">
        <div className="kicker">
          {demo
            ? "Sample recipe · illustrative only"
            : edit
              ? "Review studio"
              : cook
                ? "Cooking mode"
                : "Family cookbook"}
        </div>
        {demo && (
          <button
            className="plain"
            onClick={() => {
              delete localStorage.sample;
              sessionStorage.removeItem(key);
              location.reload();
            }}
          >
            Reset sample
          </button>
        )}
      </div>
      {edit ? (
        <input
          className="title"
          aria-label="Recipe title"
          value={r.title}
          onChange={(e) => change((d) => (d.title = e.target.value))}
        />
      ) : (
        <h2>{r.title}</h2>
      )}
      {!edit && !cook && (
        <div className="row actions">
          <button className="primary" onClick={() => go("cook/" + id)}>
            <ChefHat />
            Start cooking
          </button>
          <button className="outline" onClick={() => go("review/" + id)}>
            <PenLine />
            Edit
          </button>
          <button className="plain" onClick={() => print()}>
            <Printer />
            Print / PDF
          </button>
          <button className="plain" onClick={file}>
            <Download />
            JSON
          </button>
        </div>
      )}
      <div className="studio">
        <aside>
          {demo ? (
            <img src="/halwa.webp" alt="Illustration of carrot halwa" />
          ) : (
            <>
              <video
                ref={player}
                src={media}
                controls
                playsInline
                onTimeUpdate={(e) => tick(e.currentTarget.currentTime)}
              />
              <div className="caption">
                {current.map((s) => (
                  <div key={s.id}>
                    {s.text} {s.translation}
                  </div>
                ))}
              </div>
              <details open={edit}>
                <summary>Transcript & visual evidence</summary>
                <div className="sources">
                  {r.evidence.map((s) => (
                    <button
                      className={
                        "source " + (current.includes(s) ? "active" : "")
                      }
                      key={s.id}
                      onClick={() => seek(s)}
                    >
                      <strong>
                        {time(s.start)} · {s.kind}
                      </strong>{" "}
                      {s.text}
                      <br />
                      {s.translation}
                    </button>
                  ))}
                </div>
              </details>
            </>
          )}
          {edit && (
            <div className="panel">
              <h3>
                <CircleHelp /> Check the quantities
              </h3>
              <p>
                Confirm what you know. Keep approximate amounts as estimates or
                leave them unknown.
              </p>
              {demo && (
                <p>
                  This example has no source recording. Changes stay in this
                  browser.
                </p>
              )}
            </div>
          )}
        </aside>
        <div>
          {!cook && (
            <>
              <h3>Ingredients</h3>
              {r.ingredients.map((a, i) => (
                <div className="entry" key={i}>
                  {edit ? (
                    <>
                      <div className="pair">
                        <input
                          aria-label={"Ingredient " + (i + 1)}
                          value={a.name}
                          onChange={(e) =>
                            change(
                              (d) => (d.ingredients[i].name = e.target.value),
                            )
                          }
                        />
                        <input
                          aria-label={"Amount for " + a.name}
                          placeholder="Unknown"
                          value={a.quantity}
                          onChange={(e) =>
                            change((d) => {
                              const x = d.ingredients[i];
                              x.quantity = e.target.value;
                              x.status = x.quantity.trim()
                                ? "confirmed"
                                : "unknown";
                            })
                          }
                        />
                      </div>
                      {a.status !== "confirmed" && reviewNote("ingredient", i)}
                      {a.question && a.status !== "confirmed" && (
                        <div className="clarify">
                          <strong>{a.question}</strong>
                          {a.quantity.toLowerCase().includes("spoonful") && (
                            <div className="row">
                              {["1 tsp", "1 tbsp", "Keep spoonful"].map(
                                (answer, n) => (
                                  <button
                                    key={answer}
                                    className="chip"
                                    onClick={() =>
                                      change((d) => {
                                        if (n < 2)
                                          d.ingredients[i].quantity = answer;
                                        d.ingredients[i].status = "confirmed";
                                      })
                                    }
                                  >
                                    {answer}
                                  </button>
                                ),
                              )}
                            </div>
                          )}
                        </div>
                      )}
                    </>
                  ) : (
                    <label className="row">
                      <input type="checkbox" />
                      {a.name} · {a.quantity || "Unknown"}
                    </label>
                  )}
                  <div className="row">
                    <small className={"status " + a.status}>
                      {a.status === "confirmed"
                        ? "Confirmed by you"
                        : demo && a.status === "observed"
                          ? "Example"
                          : a.status}
                    </small>
                    {refs(a.refs)}
                    {edit && a.quantity && a.status !== "confirmed" && (
                      <button
                        className="plain"
                        onClick={() =>
                          change((d) => (d.ingredients[i].status = "confirmed"))
                        }
                      >
                        <Check />
                        Confirm
                      </button>
                    )}
                  </div>
                </div>
              ))}
              <h3>Method</h3>
            </>
          )}
          {cook && (
            <>
              <progress max={r.steps.length} value={index + 1} />
              <h3>
                Step {index + 1} of {r.steps.length}
              </h3>
            </>
          )}
          {r.steps.map((s, i) =>
            cook && i !== index ? null : (
              <motion.article
                key={i}
                initial={{ opacity: 0, x: 10 }}
                animate={{ opacity: 1, x: 0 }}
                className="entry"
              >
                {edit ? (
                  <>
                    <label>
                      Step {i + 1}
                      <textarea
                        value={s.instruction}
                        onChange={(e) =>
                          change(
                            (d) => (d.steps[i].instruction = e.target.value),
                          )
                        }
                      />
                    </label>
                    <label>
                      Visual checkpoint
                      <input
                        value={s.cue}
                        onChange={(e) =>
                          change((d) => (d.steps[i].cue = e.target.value))
                        }
                      />
                    </label>
                  </>
                ) : (
                  <h3 className={cook ? "large" : ""}>
                    {!cook && i + 1 + ". "}
                    {s.instruction}
                  </h3>
                )}
                {reviewNote("step", i)}
                <p>
                  {s.ingredients
                    .map(
                      (n) =>
                        r.ingredients[n].name +
                        " · " +
                        (r.ingredients[n].quantity || "unknown"),
                    )
                    .join(" / ")}
                </p>
                {!edit && s.cue && <p className="cue">{s.cue}</p>}
                {refs(s.refs)}
              </motion.article>
            ),
          )}
          {cook && (
            <div className="row">
              <button
                className="outline"
                onClick={() => (index ? move(index - 1) : go("recipes/" + id))}
              >
                <ArrowLeft />
                Back
              </button>
              <button
                onClick={() =>
                  st === r.steps.at(-1) ? go("recipes/" + id) : move(index + 1)
                }
              >
                {index === r.steps.length - 1 ? "Finish" : "Next step"}
                <ArrowRight />
              </button>
            </div>
          )}
          {edit && (
            <div className="save">
              <p role="alert">{err}</p>
              <div className="row between">
                <small>
                  {dirty
                    ? "Unsaved · kept in this tab"
                    : "Version " + r.version}
                </small>
                {dirty && (
                  <button
                    className="plain"
                    onClick={() => {
                      sessionStorage.removeItem(key);
                      location.reload();
                    }}
                  >
                    Discard
                  </button>
                )}
                <button
                  disabled={
                    busy ||
                    !r.title.trim() ||
                    r.ingredients.some((a) => !a.name.trim()) ||
                    r.steps.some((s) => !s.instruction.trim())
                  }
                  className="primary"
                  onClick={save}
                >
                  <Bookmark />
                  Save recipe
                </button>
              </div>
            </div>
          )}
        </div>
      </div>
    </div>
  );
}
function App() {
  const [hash, route] = state(location.hash),
    [open, toggle] = state(false);
  useEffect(() => {
    window.onhashchange = () => {
      route(location.hash);
      toggle(false);
      window.scrollTo(0, 0);
    };
  }, []);
  const [p, id] = hash.slice(2).split("/");
  const auth = config.client && !sessionStorage.token;
  return (
    <>
      <header>
        <div className="wrap bar">
          <Logo />
          <nav className={open ? "opened" : ""}>
            <a href="#/" className={!p ? "selected" : ""}>
              Home
            </a>
            <a href="#/book" className={p === "book" ? "selected" : ""}>
              <BookOpen size={19} />
              My cookbook
            </a>
            <a href="#/drafts" className={p === "drafts" ? "selected" : ""}>
              Drafts
            </a>
            {sessionStorage.token && (
              <button
                className="plain"
                onClick={() => {
                  sessionStorage.clear();
                  location.reload();
                }}
              >
                <LogOut />
                Sign out
              </button>
            )}
          </nav>
          <button onClick={() => go("new")}>
            <Plus size={19} />
            New recipe
          </button>
          <button
            className="menu plain"
            aria-label="Navigation"
            onClick={() => toggle(!open)}
          >
            <Menu />
          </button>
        </div>
      </header>
      <main key={hash}>
        {!p ? (
          <Home />
        ) : id === "sample" ? (
          <Studio
            page={p}
            job={{
              id,
              recipe: JSON.parse(localStorage.sample || "null") || sample,
              status: "READY",
              title: "",
              updated: 0,
            }}
          />
        ) : auth ? (
          <Login />
        ) : p === "new" ? (
          <New />
        ) : p === "book" || p === "drafts" ? (
          <Library draft={p === "drafts"} />
        ) : id ? (
          <Track page={p} id={id} />
        ) : (
          <Home />
        )}
      </main>
    </>
  );
}
const client = new QueryClient({
  defaultOptions: {
    queries: { retry: false, refetchOnWindowFocus: false, gcTime: 0 },
  },
});
createRoot(document.getElementById("root")!).render(
  <MotionConfig reducedMotion="user">
    <QueryClientProvider client={client}>
      <App />
    </QueryClientProvider>
  </MotionConfig>,
);
