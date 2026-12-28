import React from "react";
import { Routes, Route, Navigate } from "react-router-dom";

import Login from "./pages/Login";
import Register from "./pages/Register";
import InitialPreferences from "./pages/InitialPreferences";
import Home from "./pages/Home";
import Profile from "./pages/Profile";
import PersonalDetails from "./pages/PersonalDetails";
import TripPlanner from "./pages/TripPlanner";

function App() {
  return (
    <Routes>
      <Route path="/" element={<Navigate to="/login" />} />
      <Route path="/login" element={<Login />} />
      <Route path="/register" element={<Register />} />
      <Route path="/preferences" element={<InitialPreferences />} />
      <Route path="/home" element={<Home />} />
      <Route path="/profile" element={<Profile />} />
      <Route path="/personal-details" element={<PersonalDetails />} />
      <Route path="/plan" element={<TripPlanner />} />
    </Routes>
  );
}

export default App;