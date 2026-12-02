module.exports = {
  root: true,
  env: { browser: true, es2022: true },
  extends: [
    'eslint:recommended',
    'plugin:react/recommended',
    'plugin:react/jsx-runtime',
    'plugin:react-hooks/recommended',
  ],
  parserOptions: { ecmaVersion: 'latest', sourceType: 'module', ecmaFeatures: { jsx: true } },
  settings: { react: { version: 'detect' } },
  ignorePatterns: ['dist', 'node_modules'],
  rules: {
    // Components are documented in prose; prop-types would be noise here.
    'react/prop-types': 'off',
    'no-unused-vars': ['warn', { argsIgnorePattern: '^_' }],
    // Empty catch blocks are used deliberately around browser storage, which
    // throws in private mode and when site data is blocked.
    'no-empty': ['error', { allowEmptyCatch: true }],
  },
  overrides: [
    {
      // Build config and helper scripts run in Node, not in the browser.
      files: ['*.config.js', 'scripts/**/*.mjs', '.eslintrc.cjs'],
      env: { node: true, browser: false },
      parserOptions: { sourceType: 'module' },
    },
  ],
}
