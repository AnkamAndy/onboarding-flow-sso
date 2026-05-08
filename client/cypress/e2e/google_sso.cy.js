const SSO_USER = {
  id: 99,
  username: "jane.doe",
  email: "jane@example.com",
  firstName: "Jane",
  lastName: "Doe",
  photoUrl: "https://example.com/photo.jpg",
  completedOnboarding: false,
  is_sso: true,
};

const RETURNING_SSO_USER = {
  ...SSO_USER,
  completedOnboarding: true,
};

const ONBOARDING_SCHEMA = {
  steps: [
    [
      { name: "firstName", label: "First Name", type: "text", required: true },
      { name: "lastName", label: "Last Name", type: "text" },
      { name: "bio", label: "Bio", type: "multiline-text" },
    ],
    [
      { name: "country", label: "Country", type: "text", required: true },
      {
        name: "receiveNotifications",
        label: "I would like to receive email notifications for new messages when I'm logged out",
        type: "yes-no",
        required: true,
      },
      {
        name: "receiveUpdates",
        label: "I would like to receive updates about the product via email",
        type: "yes-no",
        required: true,
      },
    ],
  ],
};

function interceptAuthUser(userFixture) {
  cy.intercept("GET", "http://localhost:3000/auth/user", userFixture).as(
    "authUser"
  );
}

function interceptOnboarding() {
  cy.intercept("GET", "http://localhost:3000/api/onboarding", ONBOARDING_SCHEMA).as(
    "getOnboarding"
  );
}

// ─── Button Visibility ────────────────────────────────────────────────────────

describe("Google SSO - Button Visibility", () => {
  beforeEach(() => {
    // Return unauthenticated so pages don't redirect
    cy.intercept("GET", "http://localhost:3000/auth/user", {}).as("authUser");
  });

  it("shows Continue with Google button on /login", () => {
    cy.visitPath("login");
    cy.get('[data-testid="google-signin-button"]').should("be.visible");
    cy.get('[data-testid="google-signin-button"]').should(
      "contain.text",
      "Continue with Google"
    );
  });

  it("shows Continue with Google button on /register", () => {
    cy.visitPath("register");
    cy.get('[data-testid="google-signin-button"]').should("be.visible");
  });

  it("shows Continue with Google button on root /", () => {
    cy.visitPath("");
    cy.get('[data-testid="google-signin-button"]').should("be.visible");
  });
});

// ─── SSO Callback Route ───────────────────────────────────────────────────────

describe("Google SSO - Callback Route", () => {
  it("stores token and redirects to /onboarding for new SSO user", () => {
    interceptAuthUser(SSO_USER);
    interceptOnboarding();

    cy.visitPath("sso/callback?token=fake-jwt-token");

    cy.wait("@authUser");
    cy.window().its("localStorage").invoke("getItem", "messenger-token").should("eq", "fake-jwt-token");
    cy.url().should("include", "/onboarding");
  });

  it("stores token and redirects to /home for returning SSO user", () => {
    interceptAuthUser(RETURNING_SSO_USER);

    cy.visitPath("sso/callback?token=fake-jwt-token");

    cy.wait("@authUser");
    cy.url().should("match", /\/(home|homepage)/);
  });

  it("redirects to /login on missing token", () => {
    cy.intercept("GET", "http://localhost:3000/auth/user", {}).as("authUser");
    cy.visitPath("sso/callback");
    cy.url().should("include", "/login");
    cy.url().should("include", "error=missing_token");
  });

  it("redirects to /login passing through error param", () => {
    cy.intercept("GET", "http://localhost:3000/auth/user", {}).as("authUser");
    cy.visitPath("sso/callback?error=access_denied");
    cy.url().should("include", "/login");
    cy.url().should("include", "error=access_denied");
  });

  it("redirects to /login on invalid token (empty server response)", () => {
    // Auth/user returns empty object — no id — treated as invalid token
    cy.intercept("GET", "http://localhost:3000/auth/user", {}).as("authUser");
    cy.visitPath("sso/callback?token=invalid-token");
    cy.wait("@authUser");
    cy.url().should("include", "/login");
    cy.url().should("include", "error=token_invalid");
  });
});

// ─── Onboarding Skip Logic ────────────────────────────────────────────────────

describe("Google SSO - Onboarding Skip Logic", () => {
  it("SSO user starts onboarding at Step 2 (Country step)", () => {
    interceptAuthUser(SSO_USER);
    interceptOnboarding();

    cy.visitPath("sso/callback?token=sso-token");
    cy.wait("@authUser");
    cy.wait("@getOnboarding");

    // Step 2 fields are visible
    cy.contains("Country").should("be.visible");

    // Step 1 fields are not rendered
    cy.contains("First Name").should("not.exist");
    cy.contains("Bio").should("not.exist");
  });

  it("SSO user can complete onboarding with Step 2 fields only", () => {
    interceptAuthUser(SSO_USER);
    interceptOnboarding();

    cy.visitPath("sso/callback?token=sso-token");
    cy.wait("@authUser");
    cy.wait("@getOnboarding");

    cy.get("input[name=country]").type("Canada");

    // MUI Switch renders a visually hidden input — use click({force:true}) to trigger onChange
    cy.get("input[name=receiveNotifications]").click({ force: true });
    cy.get("input[name=receiveUpdates]").click({ force: true });

    // Finish button becomes enabled once all required fields are filled
    cy.contains("button", "Finish").should("not.be.disabled").click();
    cy.url().should("include", "/homepage");
  });
});

// ─── Edge Cases ───────────────────────────────────────────────────────────────

describe("Google SSO - Edge Cases", () => {
  it("repeated SSO login updates the stored token", () => {
    interceptAuthUser(RETURNING_SSO_USER);

    // First login
    cy.visitPath("sso/callback?token=token-A");
    cy.wait("@authUser");
    cy.window().its("localStorage").invoke("getItem", "messenger-token").should("eq", "token-A");

    // Second login — token gets overwritten
    interceptAuthUser(RETURNING_SSO_USER);
    cy.visitPath("sso/callback?token=token-B");
    cy.wait("@authUser");
    cy.window().its("localStorage").invoke("getItem", "messenger-token").should("eq", "token-B");
  });

  it("logout clears the token from localStorage", () => {
    // Seed token and user state
    interceptAuthUser(RETURNING_SSO_USER);
    cy.intercept("DELETE", "http://localhost:3000/auth/logout", {
      statusCode: 204,
    }).as("logout");

    cy.visitPath("sso/callback?token=session-token");
    cy.wait("@authUser");

    // After redirect to home, log out
    cy.contains("button", "Logout").click();
    cy.wait("@logout");

    cy.window()
      .its("localStorage")
      .invoke("getItem", "messenger-token")
      .should("be.null");
  });
});
