import { useEffect, useState } from "react";
import Field from "../component/Field";
import usePageTitle from "../hooks/usePageTitle";
import {
  adminLogin,
  adminLogout,
  getAdminDashboard,
  uploadAdminVideo,
} from "../api/api";

const TOKEN_KEY = "nopornintended-admin-token";

function errorMessage(error) {
  if (error.status === 429) {
    return "Too many attempts. Wait a minute and try again.";
  }
  if (typeof error.fields?.detail === "string") {
    return error.fields.detail;
  }
  const fieldErrors = Object.values(error.fields || {}).flatMap((value) =>
    Array.isArray(value) ? value : [value],
  );
  const messages = fieldErrors.filter((value) => typeof value === "string");
  return messages.join(" ") || error.message || "Something went wrong.";
}

export default function AdminDashboard() {
  usePageTitle("Video dashboard");
  const [token, setToken] = useState(
    () => sessionStorage.getItem(TOKEN_KEY) || "",
  );
  const [dashboard, setDashboard] = useState(null);
  const [sourceType, setSourceType] = useState("file");
  const [loading, setLoading] = useState(Boolean(token));
  const [loginBusy, setLoginBusy] = useState(false);
  const [uploadBusy, setUploadBusy] = useState(false);
  const [error, setError] = useState("");
  const [success, setSuccess] = useState("");

  useEffect(() => {
    if (!token) return undefined;
    let active = true;
    getAdminDashboard(token)
      .then((data) => {
        if (active) {
          setDashboard(data);
          setError("");
        }
      })
      .catch((requestError) => {
        if (!active) return;
        if (requestError.status === 401 || requestError.status === 403) {
          sessionStorage.removeItem(TOKEN_KEY);
          setToken("");
          setDashboard(null);
          setError("Your admin session expired. Sign in again.");
        } else {
          setError(errorMessage(requestError));
        }
      })
      .finally(() => {
        if (active) setLoading(false);
      });
    return () => {
      active = false;
    };
  }, [token]);

  async function handleLogin(event) {
    event.preventDefault();
    const form = event.currentTarget;
    setLoginBusy(true);
    setError("");
    try {
      const response = await adminLogin({
        username: form.elements.username.value,
        password: form.elements.password.value,
      });
      sessionStorage.setItem(TOKEN_KEY, response.token);
      setLoading(true);
      setToken(response.token);
    } catch (requestError) {
      setError(errorMessage(requestError));
    } finally {
      setLoginBusy(false);
    }
  }

  async function handleUpload(event) {
    event.preventDefault();
    const form = event.currentTarget;
    const formData = new FormData(form);
    if (!formData.get("thumbnail")?.name) formData.delete("thumbnail");
    if (!formData.get("category")) formData.delete("category");
    if (!formData.get("performer")) formData.delete("performer");
    if (sourceType === "file") {
      formData.delete("video_url");
    } else {
      formData.delete("video_file");
    }
    formData.set(
      "is_published",
      form.elements.is_published.checked ? "true" : "false",
    );

    setUploadBusy(true);
    setError("");
    setSuccess("");
    try {
      const video = await uploadAdminVideo(token, formData);
      form.reset();
      setSourceType("file");
      setSuccess(`"${video.title}" was added.`);
      try {
        setDashboard(await getAdminDashboard(token));
      } catch (requestError) {
        setError(
          `The video was added, but the recent list could not refresh: ${errorMessage(requestError)}`,
        );
      }
    } catch (requestError) {
      setError(errorMessage(requestError));
    } finally {
      setUploadBusy(false);
    }
  }

  async function handleLogout() {
    setError("");
    try {
      await adminLogout(token);
    } catch (requestError) {
      setError(
        `This browser will sign out, but the server could not revoke the session: ${errorMessage(requestError)}`,
      );
    } finally {
      sessionStorage.removeItem(TOKEN_KEY);
      setToken("");
      setDashboard(null);
      setSuccess("");
    }
  }

  return (
    <main className="admin-page">
      <div className="admin-container">
        <header className="admin-header">
          <div>
            <p className="eyebrow">Private tools</p>
            <h1 className="page-title">Video dashboard</h1>
            <p className="page-description">
              Upload a video or add a supported hosted video link.
            </p>
          </div>
          {token && (
            <button
              className="button button-secondary"
              type="button"
              onClick={handleLogout}
            >
              Sign out
            </button>
          )}
        </header>

        {!token ? (
          <form
            className="form-card form-grid admin-login"
            onSubmit={handleLogin}
          >
            <h2>Admin sign in</h2>
            {error && (
              <p className="error-text" role="alert">
                {error}
              </p>
            )}
            <Field
              label="Username"
              name="username"
              autoComplete="username"
              required
            />
            <Field
              label="Password"
              name="password"
              type="password"
              autoComplete="current-password"
              required
            />
            <div className="form-footer">
              <button className="button" type="submit" disabled={loginBusy}>
                {loginBusy ? "Signing in..." : "Sign in"}
              </button>
              <p className="field-hint">
                Use your Django staff account. Sessions expire after 8 hours.
              </p>
            </div>
          </form>
        ) : loading ? (
          <p className="loading-notice" role="status">
            Loading dashboard...
          </p>
        ) : dashboard ? (
          <div className="admin-dashboard-grid">
            <section className="form-card admin-panel">
              <h2>Upload a video</h2>
              {error && (
                <p className="error-text" role="alert">
                  {error}
                </p>
              )}
              {success && (
                <p className="success-text" role="status">
                  {success}
                </p>
              )}
              <form className="form-grid" onSubmit={handleUpload}>
                <Field label="Title" name="title" maxLength={255} required />
                <div className="admin-source-options">
                  <span className="admin-field-label" id="video-source-label">
                    Video source
                  </span>
                  <label>
                    <input
                      type="radio"
                      name="source_type"
                      value="file"
                      checked={sourceType === "file"}
                      onChange={() => setSourceType("file")}
                    />
                    Upload a file
                  </label>
                  <label>
                    <input
                      type="radio"
                      name="source_type"
                      value="url"
                      checked={sourceType === "url"}
                      onChange={() => setSourceType("url")}
                    />
                    Use a hosted video link
                  </label>
                </div>
                {sourceType === "file" ? (
                  <Field
                    label="Video file"
                    name="video_file"
                    type="file"
                    accept="video/*"
                    required
                    hint="The upload uses the project's configured media storage and counts against its storage quota."
                  />
                ) : (
                  <Field
                    label="Hosted video URL"
                    name="video_url"
                    type="url"
                    required
                    placeholder="https://…"
                    hint="Paste a direct video URL or the URL from a supported DoodStream, Streamtape, or MyUpload embed."
                  />
                )}
                <Field
                  label="Thumbnail (optional)"
                  name="thumbnail"
                  type="file"
                  accept="image/*"
                />
                <Field
                  label="Description"
                  name="description"
                  as="textarea"
                  maxLength={10000}
                />
                <div className="admin-form-columns">
                  <Field
                    label="Category"
                    name="category"
                    as="select"
                    defaultValue=""
                  >
                    <option value="">No category</option>
                    {dashboard.categories.map((category) => (
                      <option key={category.id} value={category.id}>
                        {category.name}
                      </option>
                    ))}
                  </Field>
                  <Field
                    label="Person"
                    name="performer"
                    as="select"
                    defaultValue=""
                  >
                    <option value="">No person</option>
                    {dashboard.performers.map((performer) => (
                      <option key={performer.id} value={performer.id}>
                        {performer.name}
                      </option>
                    ))}
                  </Field>
                </div>
                <Field
                  label="Duration"
                  name="duration"
                  placeholder="4:30 or 1:20:00"
                  maxLength={20}
                  hint="Optional. Use M:SS or H:MM:SS."
                />
                <label className="admin-publish-toggle">
                  <input type="checkbox" name="is_published" defaultChecked />
                  Publish immediately
                </label>
                <div className="form-footer">
                  <button
                    className="button"
                    type="submit"
                    disabled={uploadBusy}
                  >
                    {uploadBusy ? "Uploading..." : "Add video"}
                  </button>
                </div>
              </form>
            </section>

            <section className="form-card admin-panel">
              <h2>Recently added</h2>
              {dashboard.videos.length ? (
                <ul className="admin-video-list">
                  {dashboard.videos.map((video) => (
                    <li className="admin-video-item" key={video.id}>
                      <div>
                        <strong>{video.title}</strong>
                        <p className="field-hint">
                          {[video.category, video.performer]
                            .filter(Boolean)
                            .join(" / ") || "Uncategorized"}
                        </p>
                      </div>
                      <span
                        className={
                          video.is_published
                            ? "admin-status admin-status-published"
                            : "admin-status"
                        }
                      >
                        {video.is_published ? "Published" : "Draft"}
                      </span>
                    </li>
                  ))}
                </ul>
              ) : (
                <p className="field-hint">No videos have been added yet.</p>
              )}
            </section>
          </div>
        ) : (
          error && (
            <p className="error-text" role="alert">
              {error}
            </p>
          )
        )}
      </div>
    </main>
  );
}
