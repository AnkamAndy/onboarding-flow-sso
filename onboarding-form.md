# Onboarding Form — Database Design & Considerations

## Summary

- **User answers** already fit the existing `User` columns; persisting responses does not require new fields for the current form.
- **Form layout** (steps, labels, types, required flags) is what still lives in code today; making it editable without deploys means new relational tables and versioning.
- **Saving responses** should rely on authenticated identity, a strict field allowlist, one-time completion, validation on the server, and updates that bypass `User.save()` so passwords are not re-hashed.

## The Question

> Currently, the endpoint that returns the onboarding form (GET /api/onboarding) returns hardcoded data. The team has been discussing storing this information in the database instead. What changes would need to be made to the existing database? What would also need to be considered when saving the user's responses?

---

## What Already Exists

The `User` model already contains fields that correspond to the onboarding form answers: `firstName`, `lastName`, `bio`, `country`, `receiveNotifications`, `receiveUpdates`, and `completedOnboarding`. No new columns are needed to persist the user's answers.

What the database does **not** store is the form definition itself — the steps, field names, labels, types, and required flags. Those currently live as hardcoded data in the backend view.

---

## Proposed Database Changes

### To store user responses (immediate need)

No migration is required. The User table already has every column needed to store the form answers. The POST endpoint simply maps each field from the submitted steps onto the matching User column and sets `completedOnboarding = True`.

### To store the form definition (if we want it in the database)

If we want the form to be configurable without a code deploy, we'd introduce three new tables:

**OnboardingForm**
- `id` — primary key
- `version` — integer or string to track form revisions
- `isActive` — boolean to mark which form is currently live

**OnboardingStep**
- `id` — primary key
- `form` — foreign key to OnboardingForm
- `order` — integer to preserve step sequence

**OnboardingField**
- `id` — primary key
- `step` — foreign key to OnboardingStep
- `name` — the key used in the request/response (e.g., `firstName`)
- `label` — the human-readable label shown in the UI
- `type` — one of `text`, `multiline-text`, `yes-no`
- `required` — boolean
- `order` — integer to preserve field sequence within a step

With this structure, `GET /api/onboarding` would query the active form and return it in the same shape the frontend already expects — no frontend changes needed.

---

## Considerations When Saving User Responses

### 1. Authentication and ownership

The user's identity must come from the verified JWT token, not from anything in the request body. This ensures a logged-in user can only save their own onboarding data and cannot impersonate another user by sending a different user ID.

### 2. Idempotency (one-time submission)

Onboarding should only be completable once. The `completedOnboarding` flag acts as a guard: if it is already `True`, the POST endpoint rejects the request. This prevents a user from overwriting their own profile data by replaying the onboarding form.

### 3. Whitelisting allowed fields

The endpoint should only write the fields that belong to the onboarding form. Accepting arbitrary keys from the request body and writing them directly to the User model would allow a client to overwrite sensitive fields like `password`, `email`, or `completedOnboarding` itself. An explicit allowlist (`firstName`, `lastName`, `bio`, `country`, `receiveNotifications`, `receiveUpdates`) prevents this.

### 4. Avoiding password re-hashing on update

The `User.save()` method always re-hashes the password via `set_salt_and_password()`. Calling `user.save()` to persist onboarding answers would corrupt the stored password hash. Instead, use `QuerySet.update()` which writes directly to the database without triggering the model's `save()` override.

### 5. Atomicity

Setting the individual field values and flipping `completedOnboarding = True` should happen in a single atomic database write. If a write fails halfway, the user record should not be left in a partially-updated state where some fields are saved but `completedOnboarding` is still `False` (which would make the form resubmittable). A single `QuerySet.update()` call handles this.

### 6. Server-side validation

Client-side validation (disabling the Next/Finish button) is a UX convenience, not a security boundary. The backend should independently validate that required text fields are non-empty before persisting. This ensures data integrity even if someone calls the endpoint directly without going through the UI.

### 7. Handling partial completion (future consideration)

The current spec treats onboarding as an all-or-nothing submission. If we later want to support saving progress between steps (so a user can resume), we would need either a separate `OnboardingDraft` table or a way to distinguish "in progress" from "submitted." This would also require the endpoint to accept partial data without setting `completedOnboarding = True` until the final step is submitted.
