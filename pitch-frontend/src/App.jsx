import { BrowserRouter, Navigate, Route, Routes } from "react-router-dom";
import { AppShell, RequireAuth } from "./components/Layout";
import { ToastProvider } from "./components/ui";
import { AuthProvider } from "./context/AuthContext";
import Admin from "./pages/admin/Admin";
import { Login, Signup } from "./pages/Auth";
import FounderDashboard from "./pages/founder/Dashboard";
import NewPitch from "./pages/founder/NewPitch";
import PitchDetail from "./pages/founder/PitchDetail";
import InvestorDashboard from "./pages/investor/Dashboard";
import PitchReview from "./pages/investor/PitchReview";
import InvestorProfile from "./pages/investor/Profile";
import Landing from "./pages/Landing";
import Meetings from "./pages/Meetings";

export default function App() {
  return (
    <AuthProvider>
      <ToastProvider>
      <BrowserRouter>
        <Routes>
          <Route path="/" element={<Landing />} />
          <Route path="/login" element={<Login />} />
          <Route path="/signup" element={<Signup />} />

          <Route element={<RequireAuth roles={["founder", "admin"]} />}>
            <Route element={<AppShell />}>
              <Route path="/founder" element={<FounderDashboard />} />
              <Route path="/founder/new" element={<NewPitch />} />
              <Route path="/founder/pitches/:id" element={<PitchDetail />} />
              <Route path="/founder/pitches/:id/resubmit" element={<NewPitch />} />
              <Route path="/founder/meetings" element={<Meetings />} />
            </Route>
          </Route>

          <Route element={<RequireAuth roles={["investor", "admin"]} />}>
            <Route element={<AppShell />}>
              <Route path="/investor" element={<InvestorDashboard />} />
              <Route path="/investor/pitches/:id" element={<PitchReview />} />
              <Route path="/investor/meetings" element={<Meetings />} />
              <Route path="/investor/profile" element={<InvestorProfile />} />
            </Route>
          </Route>

          <Route element={<RequireAuth roles={["admin"]} />}>
            <Route element={<AppShell />}>
              <Route path="/admin" element={<Admin />} />
            </Route>
          </Route>

          {/* Old prototype email links */}
          <Route path="/meeting-confirmed/:id" element={<Navigate to="/founder/meetings" replace />} />
          <Route path="/not-selected/:id" element={<Navigate to="/founder" replace />} />
          <Route path="*" element={<Navigate to="/" replace />} />
        </Routes>
      </BrowserRouter>
      </ToastProvider>
    </AuthProvider>
  );
}
