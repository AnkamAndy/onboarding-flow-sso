import { useEffect, useState } from "react";
import {
  loginUser,
  registerUser,
  logoutUser,
  fetchCurrentUser,
} from "../api/auth";

const useAuth = () => {
  const [user, setUser] = useState({ isFetching: true });
  const [errorMessage, setErrorMessage] = useState("");
  const [snackBarOpen, setSnackBarOpen] = useState(false);

  const login = async (credentials) => {
    try {
      const data = await loginUser(credentials);
      await localStorage.setItem("messenger-token", data.token);
      setUser(data);
    } catch (error) {
      console.error(error);
      setUser({ error: error.response.data.error || "Server Error" });
    }
  };

  const register = async (credentials) => {
    try {
      const data = await registerUser(credentials);
      await localStorage.setItem("messenger-token", data.token);
      setUser(data);
    } catch (error) {
      console.error(error);
      setUser({ error: error.response.data.error || "Server Error" });
    }
  };

  const logout = async () => {
    try {
      await logoutUser();
      await localStorage.removeItem("messenger-token");
      setUser({});
    } catch (error) {
      console.error(error);
    }
  };

  useEffect(() => {
    const fetchUser = async () => {
      setUser((prev) => ({ ...prev, isFetching: true }));
      try {
        const data = await fetchCurrentUser();
        setUser(data);
      } catch (error) {
        console.error(error);
      } finally {
        setUser((prev) => ({ ...prev, isFetching: false }));
      }
    };

    fetchUser();
  }, []);

  useEffect(() => {
    if (user?.error) {
      if (typeof user.error === "string") {
        setErrorMessage(user.error);
      } else {
        setErrorMessage("Internal Server Error. Please try again");
      }
      setSnackBarOpen(true);
    }
  }, [user?.error]);

  return {
    user,
    setUser,
    login,
    register,
    logout,
    errorMessage,
    snackBarOpen,
    setSnackBarOpen,
  };
};

export default useAuth;
