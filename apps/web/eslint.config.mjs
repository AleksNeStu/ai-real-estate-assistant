import nextVitals from "eslint-config-next/core-web-vitals";
import nextTs from "eslint-config-next/typescript";
import jsxA11y from "eslint-plugin-jsx-a11y";

const eslintConfig = [
  ...nextVitals,
  ...nextTs,
  {
    name: "global-ignores",
    ignores: [
      ".next/**",
      "out/**",
      "build/**",
      "coverage/**",
      "next-env.d.ts",
    ],
  },
  {
    // The design tokens have one address: the raw HSL variables in
    // `app/globals.css`, which Tailwind reads through the `@theme inline`
    // aliases. A component writes a utility or `hsl(var(--x))` - never
    // `var(--color-*)`, which is a build-time alias and not a runtime value,
    // and never a hex literal, which no theme can move.
    name: "design-tokens",
    files: ["src/**/*.{ts,tsx}"],
    ignores: [
      // The one place the literals live: the map engines cannot read CSS.
      "src/lib/palette.ts",
      // The Google brand colours, which are a brand and not a theme.
      "src/components/auth/OAuthButtons.tsx",
      // The browser chrome colour, which lives in the metadata.
      "src/app/**/layout.tsx",
    ],
    rules: {
      "no-restricted-syntax": [
        "error",
        {
          selector: "Literal[value=/var\\(--color-/]",
          message:
            "Use the Tailwind utility or hsl(var(--token)). The --color-* aliases are a build-time mapping, not a runtime value.",
        },
        {
          selector: "Literal[value=/^#[0-9a-fA-F]{3,8}$/]",
          message:
            "A hex literal cannot follow the theme. Use a token - or lib/palette.ts when the consumer is the map engine.",
        },
        {
          selector: "JSXAttribute[value.value=/^#[0-9a-fA-F]{3,8}$/]",
          message:
            "A hex literal cannot follow the theme. Use a token - or lib/palette.ts when the consumer is the map engine.",
        },
        // The type scale and the page measures (DESIGN.md §3, §5). A pixel
        // font size or a page-wide max-width written in place is how the
        // design drifted into a dozen widths and four hundred font sizes.
        {
          selector: "Literal[value=/\\btext-\\[[0-9.]+px\\]/]",
          message:
            "Use the type scale (text-micro/annot/label/app/body/lede/h3/title/section/hero), not a pixel size.",
        },
        {
          selector: "TemplateElement[value.raw=/\\btext-\\[[0-9.]+px\\]/]",
          message:
            "Use the type scale (text-micro/annot/label/app/body/lede/h3/title/section/hero), not a pixel size.",
        },
        {
          selector:
            "Literal[value=/(?:^|\\s|:)-?(?:size|[hw]|min-[hw]|max-[hw]|leading|[pm][xytrbl]?|gap(?:-[xy])?|top|left|right|bottom|inset(?:-[xy])?|rounded(?:-[a-z]+)?)-\\[[0-9.]+px\\]/]",
          message:
            "Use the 4px spacing scale, a size step or a type-scale token, not an arbitrary pixel value (DESIGN.md §5, §9).",
        },
        {
          selector: "Literal[value=/\\bmax-w-\\[[0-9]{4}px\\]/]",
          message:
            "A page takes its width from max-w-page / max-w-app / max-w-read (DESIGN.md §5).",
        },
        {
          selector: "Literal[value=/\\b(?:min-h|h)-\\[calc\\(100d?vh-(?:56px|4rem)\\)\\]/]",
          message: "Use calc(100vh-var(--topbar-h)) - the header height has one token.",
        },
      ],
    },
  },
  {
    // The accessibility rules that can be read off the markup: a control
    // without a name, an image without an alternative, a click handler on a
    // non-interactive element. The axe-core gate in CI proves the assembled
    // route; this gate catches the mistake at the line it was written.
    //
    // The plugin itself is already registered by eslint-config-next, which
    // turns on six of the rules; this block turns on the rest of the
    // recommended set.
    name: "jsx-a11y",
    files: ["src/**/*.{ts,tsx}"],
    rules: {
      ...jsxA11y.flatConfigs.recommended.rules,
    },
  },
  {
    rules: {
      // Disable the pages directory check for monorepo setup
      "@next/next/no-html-link-for-pages": "off",
      // Allow unused vars with _ prefix (intentionally unused parameters)
      "@typescript-eslint/no-unused-vars": ["warn", { argsIgnorePattern: "^_", varsIgnorePattern: "^_" }],
      // Allow <img> for dynamic external URLs where Next.js Image optimization isn't applicable
      "@next/next/no-img-element": "off",
      // Disabled 2026-08-15 after eslint-plugin-react-hooks bump pulled in
      // these new opt-in rules. 15 admin/chat/agent pages violate them
      // (loadXxx() in useEffect, StatusBadge declared inside parent, etc.).
      // Re-enable per-page as code is refactored to use a data-fetching
      // library (SWR / React Query) instead of the manual fetch + setState
      // pattern. Tracked in CHANGELOG `[Unreleased]` 2026-08-15.
      "react-hooks/set-state-in-effect": "off",
      "react-hooks/static-components": "off",
      "react-hooks/immutability": "off",
      "react-hooks/preserve-manual-memoization": "off",
    },
  },
];

export default eslintConfig;
