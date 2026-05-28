import axios from "axios";

export const fetchOnboardingSchema = async () => {
  const { data } = await axios.get("/api/onboarding");
  return data;
};
