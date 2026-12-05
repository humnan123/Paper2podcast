import ReviewPage from "./pages/ReviewPage";
import { useEffect, useState } from "react";
import ChairPapers from "./pages/ChairPapers";
import ReviewerAssignments from "./pages/ReviewerAssignments";
import {
  BrowserRouter,
  Routes,
  Route,
} from "react-router-dom";

import Navbar from "./components/Navbar";
import Protected from "./components/Protected";

import { api } from "./api";

import Register from "./pages/Register";
import VerifyOTP from "./pages/VerifyOTP";
import Login from "./pages/Login";
import ForgotPassword from "./pages/ForgotPassword";
import ResetPassword from "./pages/ResetPassword";
import AdminConferences from "./pages/AdminConferences";
import BrowseConferences from "./pages/BrowseConferences";
import SubmitPaper from "./pages/SubmitPaper";
import MyPapers from "./pages/MyPapers";
import ChairPaperDetail from "./pages/ChairPaperDetail";


const Page = ({ title }) => (
  <h2 style={{ padding: 16 }}>
    {title}
  </h2>
);


function Home() {

  const [status, setStatus] = useState(
    "checking..."
  );


  useEffect(() => {

    api("/health")
      .then((data) => {
        setStatus(data.status);
      })
      .catch((error) => {
        setStatus(
          "error: " + error.message
        );
      });

  }, []);


  return (
    <div style={{ padding: 16 }}>
      <h2>
        Hello world. Backend status: {status}
      </h2>
    </div>
  );

}



export default function App() {

return (

<BrowserRouter>

<Navbar />

<Routes>


{/* Home */}

<Route
path="/"
element={<Home />}
/>



{/* Authentication */}

<Route
path="/register"
element={<Register />}
/>


<Route
path="/verify-otp"
element={<VerifyOTP />}
/>


<Route
path="/login"
element={<Login />}
/>


<Route
path="/forgot-password"
element={<ForgotPassword />}
/>


<Route
path="/reset-password"
element={<ResetPassword />}
/>



{/* Author protected pages */}

<Route
path="/submit"
element={
<Protected allowedRoles={["author"]}>
<SubmitPaper />
</Protected>
}
/>


<Route
path="/my-papers"
element={
<Protected allowedRoles={["author"]}>
<MyPapers />
</Protected>
}
/>



{/* Reviewer protected pages */}

<Route
path="/assignments"
element={
<Protected allowedRoles={["reviewer"]}>
<ReviewerAssignments />
</Protected>
}
/>


<Route
path="/reviews/:assignmentId"
element={
<Protected allowedRoles={["reviewer"]}>
<ReviewPage />
</Protected>
}
/>



{/* Chairperson protected pages */}

<Route
  path="/chair/papers"
  element={
    <Protected allowedRoles={["chairperson"]}>
      <ChairPapers />
    </Protected>
  }
/>

<Route
path="/chair/papers/:paperId"
element={
<Protected allowedRoles={["chairperson"]}>
<ChairPaperDetail />
</Protected>

}
/>



{/* Admin page (Part 3) */}

<Route
path="/admin/conferences"
element={
<Protected allowedRoles={["admin"]}>
<AdminConferences />
</Protected>
}
/>



{/* Public conference browsing */}

<Route
path="/conferences"
element={
<BrowseConferences />
}
/>



</Routes>


</BrowserRouter>

);

}