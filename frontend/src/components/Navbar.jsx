import { Link, useNavigate } from "react-router-dom";

export default function Navbar() {

  const role = localStorage.getItem("role") || "guest";
  const token = localStorage.getItem("token");
  const navigate = useNavigate();


  const logout = () => {
    localStorage.removeItem("token");
    localStorage.removeItem("role");
    navigate("/login");
  };


  return (
    <nav
      style={{
        padding: "15px",
        borderBottom: "1px solid #ddd"
      }}
    >

      <Link to="/">
        Paper CMS
      </Link>


      {" | "}

      <Link to="/conferences">
        Conferences
      </Link>


      {!token && (
        <>
          {" | "}

          <Link to="/login">
            Login
          </Link>

          {" | "}

          <Link to="/register">
            Register
          </Link>

          {" | "}

          <Link to="/verify-otp">
            Verify OTP
          </Link>
        </>
      )}


      {/* Author options */}
      {role === "author" && (
        <>
          {" | "}

          <Link to="/submit">
            Submit Paper
          </Link>

          {" | "}

          <Link to="/my-papers">
            My Papers
          </Link>
        </>
      )}


      {/* Reviewer options */}
      {role === "reviewer" && (
        <>
          {" | "}

          <Link to="/assignments">
            My Assignments
          </Link>
        </>
      )}


      {/* Chairperson options */}
      {role === "chairperson" && (
        <>
          {" | "}

          <Link to="/chair/papers">
            Manage Papers
          </Link>
        </>
      )}


      {/* Admin options */}
      {role === "admin" && (
        <>
          {" | "}

          <Link to="/admin/conferences">
            Admin Conferences
          </Link>
        </>
      )}


      {token && (
        <>
          {" | "}

          <button onClick={logout}>
            Logout
          </button>
        </>
      )}


      <span style={{ marginLeft: "20px" }}>
        Role: {role}
      </span>

    </nav>
  );
}
