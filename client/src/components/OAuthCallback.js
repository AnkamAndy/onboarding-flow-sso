import React, { useEffect } from "react";
import { useSearchParams, useNavigate } from "react-router-dom";
import axios from "axios";

const OAuthCallback = ({ setUser }) => {
  const [searchParams] = useSearchParams();
  const navigate = useNavigate();

  useEffect(() => {
    const token = searchParams.get("token");
    const error = searchParams.get("error");

    if (error) {
      navigate(`/login?error=${error}`);
      return;
    }

    if (!token) {
      navigate("/login?error=missing_token");
      return;
    }

    localStorage.setItem("messenger-token", token);

    axios
      .get("/auth/user")
      .then(({ data }) => {
        if (!data || !data.id) {
          navigate("/login?error=token_invalid");
          return;
        }
        setUser(data);
        if (data.completedOnboarding) {
          navigate("/home");
        } else {
          navigate("/onboarding");
        }
      })
      .catch(() => {
        navigate("/login?error=token_invalid");
      });
  }, []); // eslint-disable-line react-hooks/exhaustive-deps

  return <div>Completing sign in...</div>;
};

export default OAuthCallback;
