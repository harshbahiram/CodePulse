export const categoryNames = {
  intelligence: "Repository intelligence", code_quality: "Code quality", security: "Security",
  architecture: "Architecture", performance: "Performance",
};
export const categories = Object.keys(categoryNames);
export function repositoryURL(input) {
  const match = /^https:\/\/github\.com\/([a-z\d]+(?:-[a-z\d]+)*)\/([a-z\d_.-]+)\/?$/i.exec(input.trim());
  if (!match) return null;
  const [, owner, name] = match;
  const repo = name.replace(/\.git$/, "");
  return owner.length <= 39 && repo && repo.length <= 100 && ![".", ".."].includes(repo)
    ? "https://github.com/" + owner + "/" + repo : null;
}
