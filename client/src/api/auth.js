import axios from "axios";

export const loginUser = async (credentials) => {
  const { data } = await axios.post("/auth/login", credentials);
  return data;
};

export const registerUser = async (credentials) => {
  const { data } = await axios.post("/auth/register", credentials);
  return data;
};

export const logoutUser = async () => {
  await axios.delete("/auth/logout");
};

export const fetchCurrentUser = async () => {
  const { data } = await axios.get("/auth/user");
  return data;
};
