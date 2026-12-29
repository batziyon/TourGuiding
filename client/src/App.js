import React from "react";
import { Routes, Route, Navigate } from "react-router-dom";

import Login from "./pages/Login";
import Register from "./pages/Register";
import InitialPreferences from "./pages/InitialPreferences";
import Home from "./pages/Home";
import Profile from "./pages/Profile";
import PersonalDetails from "./pages/PersonalDetails";
import TripPlanner from "./pages/TripPlanner";
import { hasSession } from "./auth";

function Protected({ children }) {
  return hasSession() ? children : <Navigate to="/login" replace />;
}

function App() {
  return (
    <Routes>
      <Route path="/" element={<Navigate to="/login" replace />} />

      <Route path="/login" element={<Login />} />
      <Route path="/register" element={<Register />} />

      <Route
        path="/preferences"
        element={
          <Protected>
            <InitialPreferences />
          </Protected>
        }
      />

      <Route
        path="/home"
        element={
          <Protected>
            <Home />
          </Protected>
        }
      />

      <Route
        path="/profile"
        element={
          <Protected>
            <Profile />
          </Protected>
        }
      />

      <Route
        path="/personal-details"
        element={
          <Protected>
            <PersonalDetails />
          </Protected>
        }
      />

      <Route
        path="/plan"
        element={
          <Protected>
            <TripPlanner />
          </Protected>
        }
      />
    </Routes>
  );
}

export default App;
