import React, { useEffect, useState } from "react";
import { useNavigate } from "react-router-dom";
import { fetchOnboardingSchema } from "../api/onboarding";
import { Grid, Button, FormControl, Paper, Typography } from "@mui/material";
import Toggle from "./Inputs/Toggle";
import TextInput from "./Inputs/TextInput";

const Onboarding = ({ user }) => {
  const navigate = useNavigate();

  const [onboardingForm, setOnboardingForm] = useState({ isFetching: true });
  const [onboardingData, setOnboardingData] = useState({});
  const [currentStep, setCurrentStep] = useState(user?.is_sso ? 1 : 0);

  useEffect(() => {
    const fetchOnboardingFormData = async () => {
      setOnboardingForm((prev) => ({ ...prev, isFetching: true }));
      try {
        const data = await fetchOnboardingSchema();
        setOnboardingForm(data);
      } catch (error) {
        console.error(error);
      } finally {
        setOnboardingForm((prev) => ({ ...prev, isFetching: false }));
      }
    };

    fetchOnboardingFormData();
  }, []);

  const onInputChange = (event, type = "text") => {
    setOnboardingData((prevData) => ({
      ...prevData,
      [event.target.name]:
        type === "checkbox" ? event.target.checked : event.target.value,
    }));
  };

  const steps = onboardingForm?.steps || [];
  const isLastStep = currentStep === steps.length - 1;
  const currentFields = steps[currentStep] || [];

  const isStepValid = () =>
    currentFields.every((field) => {
      if (!field.required) return true;
      if (field.type === "yes-no") {
        return (
          Object.prototype.hasOwnProperty.call(onboardingData, field.name) &&
          typeof onboardingData[field.name] === "boolean"
        );
      }
      return Boolean(onboardingData[field.name]?.trim?.());
    });

  const handleBack = () => setCurrentStep((s) => s - 1);
  const handleNext = () => setCurrentStep((s) => s + 1);
  const handleFinish = () =>
    navigate("/homepage", { state: { onboarding: true } });

  const renderField = (field) => {
    const { name, label, type, required } = field;
    if (type === "yes-no") {
      return (
        <FormControl fullWidth sx={{ p: 2 }} key={name}>
          <Toggle
            label={label}
            name={name}
            required={required}
            onChange={onInputChange}
            onboardingData={onboardingData}
          />
        </FormControl>
      );
    }
    return (
      <FormControl fullWidth sx={{ p: 2 }} key={name}>
        <TextInput
          label={label}
          name={name}
          required={required}
          onboardingData={onboardingData}
          onChange={onInputChange}
          textarea={type === "multiline-text"}
        />
      </FormControl>
    );
  };

  const renderButton = (text, onClick, disabled = false) => (
    <Button
      sx={{
        mt: 4,
        alignContent: "right",
        bgcolor: "#3A8DFF",
        px: 3.75,
        py: 0.625,
        color: "white",
        fontSize: "15px",
        "&:disabled": {
          color: "white",
          fontSize: "15px",
          bgcolor: "lightgrey",
        },
        "&:hover": {
          bgcolor: "#3A8DFF",
        },
      }}
      type="button"
      variant="contained"
      size="large"
      onClick={onClick}
      disabled={disabled}
    >
      {text}
    </Button>
  );

  if (onboardingForm?.isFetching) {
    return <div>Loading...</div>;
  }

  const stepValid = isStepValid();

  return (
    <Grid container justifyContent="center">
      <Paper
        sx={{
          padding: 5,
          backgroundColor: "#F7F9FD",
          width: "30%",
        }}
      >
        {currentFields.map(renderField)}

        <FormControl fullWidth sx={{ p: 2 }}>
          {!stepValid && (
            <Typography sx={{ color: "red" }}>
              Please fill all the required fields before proceeding.
            </Typography>
          )}

          <Grid container justifyContent="space-between">
            <Grid item>
              {currentStep > 0 && renderButton("Back", handleBack)}
            </Grid>
            <Grid item>
              {isLastStep
                ? renderButton("Finish", handleFinish, !stepValid)
                : renderButton("Next", handleNext, !stepValid)}
            </Grid>
          </Grid>
        </FormControl>
      </Paper>
    </Grid>
  );
};

export default Onboarding;
