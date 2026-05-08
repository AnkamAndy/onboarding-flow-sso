import React from "react";
import { Button } from "@mui/material";

const GoogleSignInButton = ({ onClick }) => (
  <Button
    variant="outlined"
    fullWidth
    onClick={onClick}
    sx={{ mt: 2 }}
    data-testid="google-signin-button"
  >
    Continue with Google
  </Button>
);

export default GoogleSignInButton;
