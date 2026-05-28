import React from "react";
import { Route, Routes } from "react-router-dom";

import Signup from "./Signup.js";
import Login from "./Login.js";
import { SnackbarError, Home, Onboarding, OAuthCallback } from "./components";
import useAuth from "./hooks/useAuth";

const AppRoutes = () => {
  const {
    user,
    setUser,
    login,
    register,
    logout,
    errorMessage,
    snackBarOpen,
    setSnackBarOpen,
  } = useAuth();

  if (user?.isFetching) {
    return <div>Loading...</div>;
  }

  return (
    <>
      {snackBarOpen && (
        <SnackbarError
          setSnackBarOpen={setSnackBarOpen}
          errorMessage={errorMessage}
          snackBarOpen={snackBarOpen}
        />
      )}
      <Routes>
        <Route path="/login" element={<Login user={user} login={login} />} />
        <Route
          path="/register"
          element={<Signup user={user} register={register} />}
        />
        <Route
          exact
          path="/"
          element={<Signup user={user} register={register} />}
        />
        <Route path="/home" element={<Home user={user} logout={logout} />} />
        <Route
          path="/homepage"
          element={<Home user={user} logout={logout} />}
        />
        <Route path="/onboarding" element={<Onboarding user={user} />} />
        <Route
          path="/sso/callback"
          element={<OAuthCallback setUser={setUser} />}
        />
      </Routes>
    </>
  );
};

export default AppRoutes;
