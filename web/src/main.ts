import "./components/app-shell";

const root = document.querySelector<HTMLElement>("#app");

if (root) {
  root.innerHTML = "<app-shell></app-shell>";
}
