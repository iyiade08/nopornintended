import assert from "node:assert/strict";
import { test } from "node:test";
import { hostedVideo } from "../src/lib/hostedVideo.js";

test("recognizes the supplied DoodStream embed and its download page", () => {
  assert.deepEqual(hostedVideo("https://playmogo.com/e/yanwrem8jj2b"), {
    provider: "DoodStream",
    embedUrl: "https://playmogo.com/e/yanwrem8jj2b",
    downloadUrl: "https://playmogo.com/d/yanwrem8jj2b",
  });
  assert.equal(
    hostedVideo("https://doodstream.com/d/abc123/?ignored=1#fragment").embedUrl,
    "https://doodstream.com/e/abc123",
  );
});

test("normalizes Streamtape viewing and embed links without using their filenames", () => {
  const expected = {
    provider: "Streamtape",
    embedUrl: "https://streamtape.com/e/AbC123xYz",
    downloadUrl: "https://streamtape.com/v/AbC123xYz",
    downloadLabel: "Open on Streamtape",
  };
  for (const value of [
    "https://streamtape.com/v/AbC123xYz/Neutral_Test_Clip.mp4",
    "https://streamtape.com/v/AbC123xYz/Clip%20with%20spaces.mp4?ignored=1#fragment",
    "https://streamtape.com/v/AbC123xYz",
    "https://www.streamtape.com/v/AbC123xYz/",
    "https://streamtape.com/e/AbC123xYz",
    "https://streamtape.com/e/AbC123xYz/?ignored=1",
  ])
    assert.deepEqual(hostedVideo(value), expected, value);
});

test("rejects untrusted or malformed Streamtape links", () => {
  for (const value of [
    "http://streamtape.com/e/abc123",
    "https://streamtape.com.evil.test/e/abc123",
    "https://streamtape.com@evil.test/e/abc123",
    "https://someone@streamtape.com/e/abc123",
    "https://streamtape.com:8443/e/abc123",
    "https://streamtape.com/settings",
    "https://streamtape.com/d/abc123",
    "https://streamtape.com/e/abc123/extra",
    "https://streamtape.com/v/abc123/filename/extra",
    "https://streamtape.com/e/abc%2F123",
    "https://streamtape.com/v/abc%2F123/Neutral_Test_Clip.mp4",
    "https://unknown-streamtape.test/e/abc123",
  ])
    assert.equal(hostedVideo(value), null, value);
});

test("recognizes MyUpload embed URLs and canonicalizes optional URL suffixes", () => {
  const expected = {
    provider: "MyUpload",
    embedUrl: "https://myupload.us/embed/TestVideo123",
    downloadUrl: "https://myupload.us/embed/TestVideo123",
    downloadLabel: "Open on MyUpload",
  };
  for (const value of [
    "https://myupload.us/embed/TestVideo123",
    "https://myupload.us/embed/TestVideo123/?ignored=1#fragment",
  ])
    assert.deepEqual(hostedVideo(value), expected, value);
});

test("rejects untrusted or malformed MyUpload links", () => {
  for (const value of [
    "http://myupload.us/embed/TestVideo123",
    "https://myupload.us.evil.test/embed/TestVideo123",
    "https://myupload.us@evil.test/embed/TestVideo123",
    "https://someone@myupload.us/embed/TestVideo123",
    "https://myupload.us:8443/embed/TestVideo123",
    "https://myupload.us/video/TestVideo123",
    "https://myupload.us/embed/TestVideo123/extra",
    "https://myupload.us/embed/Test%2FVideo123",
    '<iframe src="https://myupload.us/embed/TestVideo123"></iframe>',
  ])
    assert.equal(hostedVideo(value), null, value);
});

test("file sources and arbitrary websites never become trusted embeds", () => {
  for (const value of [
    null,
    "",
    "/media/video.mp4",
    "https://nopornintendedvideos.b-cdn.net/video.mp4",
    "https://example.com/e/abc123",
    "https://playmogo.com.evil.test/e/abc123",
    "https://playmogo.com@evil.test/e/abc123",
    "https://someone@playmogo.com/e/abc123",
    "https://playmogo.com:8443/e/abc123",
    "http://playmogo.com/e/abc123",
    "https://playmogo.com/settings",
    "https://playmogo.com/e/abc123/extra",
    "https://playmogo.com/e/abc%2F123",
    "javascript:alert(1)",
    '<iframe src="https://playmogo.com/e/abc123"></iframe>',
  ])
    assert.equal(hostedVideo(value), null, String(value));
});
