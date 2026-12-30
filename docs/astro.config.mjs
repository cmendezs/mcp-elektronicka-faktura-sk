import { defineConfig } from "astro/config";
import starlight from "@astrojs/starlight";
import starlightLlmsTxt from "starlight-llms-txt";

export default defineConfig({
  site: "https://cmendezs.github.io",
  base: "/mcp-elektronicka-faktura-sk/",
  integrations: [
    starlight({
      title: "mcp-elektronicka-faktura-sk",
      description: "Slovak e-invoicing (Peppol BIS Billing 3): build and validate for any certified provider",
      customCss: ["./src/styles/docs-theme.css"],
      social: [
        { icon: "github", label: "GitHub", href: "https://github.com/cmendezs/mcp-elektronicka-faktura-sk" },
      ],
      locales: {
        root: { label: "English", lang: "en" },
        sk: { label: "Slovenčina", lang: "sk" },
      },
      sidebar: [
        { label: "Overview", link: "/" },
        { label: "Tools", link: "/tools/" },
        { label: "Changelog", link: "/changelog/" },
        { label: "Contributing", link: "/contributing/" },
        { label: "Security", link: "/security/" },
        { label: "Code of Conduct", link: "/code-of-conduct/" },
      ],
      plugins: [
        starlightLlmsTxt({
          projectName: "mcp-elektronicka-faktura-sk",
          description: "Slovak e-invoicing (Peppol BIS Billing 3): build and validate for any certified provider",
          customSets: [
            {
              label: "Key links",
              description: "PyPI and MCP registry entries",
              links: ["https://pypi.org/project/mcp-elektronicka-faktura-sk/", "https://registry.modelcontextprotocol.io/v0/servers?search=io.github.cmendezs/mcp-elektronicka-faktura-sk"],
            },
          ],
        }),
      ],
    }),
  ],
});
