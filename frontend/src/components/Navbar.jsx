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
    <nav className="navbar">
      <Link to="/" className="brand">Paper CMS</Link>
      <Link to="/conferences">Conferences</Link>

      {!token && (
        <>
          <Link to="/login">Login</Link>
          <Link to="/register">Register</Link>
          <Link to="/verify-otp">Verify OTP</Link>
        </>
      )}

      {role === "author" && (
        <>
          <Link to="/submit">Submit Paper</Link>
          <Link to="/my-papers">My Papers</Link>
        </>
      )}

      {role === "reviewer" && <Link to="/assignments">My Assignments</Link>}
      {role === "chairperson" && <Link to="/chair/papers">Manage Papers</Link>}
      {role === "admin" && <Link to="/admin/conferences">Admin Conferences</Link>}

      <span className="spacer" />
      <span className="role">{role}</span>
      {token && <button onClick={logout}>Logout</button>}
    </nav>
  );
}