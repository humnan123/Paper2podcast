import { useState } from "react";
import { useNavigate } from "react-router-dom";
import { api } from "../api";

const HOME_BY_ROLE = {
  author: "/my-papers",
  reviewer: "/assignments",
  chairperson: "/chair/papers",
  admin: "/admin/conferences",
};

export default function Login() {
  const navigate = useNavigate();
  const [form, setForm] = useState({ email: "", password: "" });
  const [error, setError] = useState("");

  const submit = async (e) => {
    e.preventDefault();
    setError("");

    try {
      const data = await api("/auth/login", {
        method: "POST",
        body: form,
      });

      localStorage.setItem("token", data.access_token);
      localStorage.setItem("role", data.role);

      navigate(HOME_BY_ROLE[data.role] || "/", { replace: true });
    } catch (err) {
      setError(err.message);
    }
  };

  return (
    <div>
      <h2>Login</h2>

      <form onSubmit={submit}>
        <input
          placeholder="Email"
          value={form.email}
          onChange={(e) => setForm({ ...form, email: e.target.value })}
        />

        <input
          type="password"
          placeholder="Password"
          value={form.password}
          onChange={(e) => setForm({ ...form, password: e.target.value })}
        />

        <button>Login</button>
      </form>

      {error && <p style={{ color: "red" }}>{error}</p>}
    </div>
  );
}