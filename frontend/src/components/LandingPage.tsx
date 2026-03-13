import React from "react";
import { useNavigate } from "react-router-dom";
import { useTranslation } from "react-i18next";
import { useAuth } from "../auth/AuthContext";

const LandingPage: React.FC = () => {
  const { t } = useTranslation();
  const navigate = useNavigate();
  const { isAuthenticated } = useAuth();

  React.useEffect(() => {
    if (isAuthenticated) {
      navigate("/app");
    }
  }, [isAuthenticated, navigate]);

  const workflowSteps = [
    { number: "1", icon: "📄", titleKey: "landing.workflow.steps.0.title", descKey: "landing.workflow.steps.0.desc" },
    { number: "2", icon: "🏷️", titleKey: "landing.workflow.steps.1.title", descKey: "landing.workflow.steps.1.desc" },
    { number: "3", icon: "🧠", titleKey: "landing.workflow.steps.2.title", descKey: "landing.workflow.steps.2.desc" },
  ];

  const features = [
    { icon: "🔍", titleKey: "landing.features.items.0.title", descKey: "landing.features.items.0.desc" },
    { icon: "✏️", titleKey: "landing.features.items.1.title", descKey: "landing.features.items.1.desc" },
    { icon: "🗂️", titleKey: "landing.features.items.2.title", descKey: "landing.features.items.2.desc" },
    { icon: "👥", titleKey: "landing.features.items.3.title", descKey: "landing.features.items.3.desc" },
  ];

  return (
    <div className="min-h-screen bg-gradient-to-br from-blue-50 via-white to-blue-50">
      <header className="sticky top-0 z-50 border-b border-blue-200 bg-white/80 backdrop-blur-sm">
        <div className="mx-auto flex max-w-6xl items-center justify-between px-4 py-4 sm:px-6 lg:px-8">
          <div>
            <h1 className="text-2xl font-bold text-gray-900">{t("landing.header.title")}</h1>
            <p className="text-sm text-gray-600">{t("landing.header.subtitle")}</p>
          </div>
          <button
            onClick={() => navigate("/login")}
            className="rounded-md bg-blue-600 px-4 py-2 text-sm font-semibold text-white transition-colors hover:bg-blue-700"
          >
            {t("landing.header.login")}
          </button>
        </div>
      </header>

      <section className="mx-auto max-w-6xl px-4 py-20 sm:px-6 lg:px-8">
        <div className="grid items-center gap-12 md:grid-cols-2">
          <div>
            <h2 className="mb-6 text-5xl font-bold leading-tight text-gray-900 md:text-6xl">
              {t("landing.hero.title")}
            </h2>
            <p className="mb-4 text-xl leading-relaxed text-gray-700">{t("landing.hero.line1")}</p>
            <p className="mb-8 text-lg leading-relaxed text-gray-600">{t("landing.hero.line2")}</p>
            <div className="flex gap-4">
              <button
                onClick={() => navigate("/login")}
                className="rounded-lg bg-blue-600 px-8 py-3 font-semibold text-white transition-colors hover:bg-blue-700"
              >
                {t("landing.hero.start")}
              </button>
              <button
                onClick={() => document.getElementById("workflow")?.scrollIntoView({ behavior: "smooth" })}
                className="rounded-lg border-2 border-blue-600 px-8 py-3 font-semibold text-blue-600 transition-colors hover:bg-blue-50"
              >
                {t("landing.hero.more")}
              </button>
            </div>
          </div>
          <div className="hidden md:block">
            <div className="rounded-lg border-2 border-blue-200 bg-gradient-to-br from-blue-100 to-blue-50 p-8">
              <div className="space-y-4 text-center">
                <div className="mb-4 text-5xl">📜</div>
                <p className="font-semibold text-gray-700">{t("landing.heroCard.doc")}</p>
                <div className="my-4 text-2xl">↓</div>
                <div className="rounded border border-blue-200 bg-white p-3 text-sm text-gray-700">
                  <p className="mb-2 font-semibold">{t("landing.heroCard.annotatedTitle")}</p>
                  <p className="text-xs">{t("landing.heroCard.annotatedDesc")}</p>
                </div>
                <div className="my-4 text-2xl">↓</div>
                <div className="rounded border border-blue-200 bg-white p-3 text-sm text-gray-700">
                  <p className="mb-2 font-semibold">{t("landing.heroCard.modelTitle")}</p>
                  <p className="text-xs">{t("landing.heroCard.modelDesc")}</p>
                </div>
              </div>
            </div>
          </div>
        </div>
      </section>

      <section id="workflow" className="border-y-2 border-blue-200 bg-white py-16">
        <div className="mx-auto max-w-6xl px-4 sm:px-6 lg:px-8">
          <h3 className="mb-12 text-center text-4xl font-bold text-gray-900">{t("landing.workflow.title")}</h3>
          <div className="grid gap-8 md:grid-cols-3">
            {workflowSteps.map((step, idx) => (
              <div key={idx} className="rounded-lg border-2 border-blue-200 bg-blue-50 p-6">
                <div className="mb-4 flex items-start gap-4">
                  <div className="text-4xl">{step.icon}</div>
                  <div className="flex h-10 w-10 flex-shrink-0 items-center justify-center rounded-full bg-blue-600 text-lg font-bold text-white">
                    {step.number}
                  </div>
                </div>
                <h4 className="mb-2 text-lg font-semibold text-gray-900">{t(step.titleKey)}</h4>
                <p className="text-sm text-gray-700">{t(step.descKey)}</p>
              </div>
            ))}
          </div>
        </div>
      </section>

      <section className="mx-auto max-w-6xl px-4 py-16 sm:px-6 lg:px-8">
        <h3 className="mb-12 text-center text-4xl font-bold text-gray-900">{t("landing.features.title")}</h3>
        <div className="grid gap-8 md:grid-cols-2">
          {features.map((feature, idx) => (
            <div
              key={idx}
              className="rounded-lg border-2 border-blue-100 bg-white p-6 transition-colors hover:border-blue-300"
            >
              <div className="flex items-start gap-4">
                <div className="flex-shrink-0 text-3xl">{feature.icon}</div>
                <div>
                  <h4 className="mb-2 text-lg font-semibold text-gray-900">{t(feature.titleKey)}</h4>
                  <p className="text-sm text-gray-700">{t(feature.descKey)}</p>
                </div>
              </div>
            </div>
          ))}
        </div>
      </section>

      <section className="bg-blue-600 py-16 text-white">
        <div className="mx-auto max-w-6xl px-4 text-center sm:px-6 lg:px-8">
          <h3 className="mb-4 text-4xl font-bold">{t("landing.cta.title")}</h3>
          <p className="mb-8 text-lg text-blue-50">{t("landing.cta.desc")}</p>
          <button
            onClick={() => navigate("/login")}
            className="rounded-lg bg-white px-8 py-3 text-lg font-bold text-blue-600 transition-colors hover:bg-blue-50"
          >
            {t("landing.cta.action")}
          </button>
        </div>
      </section>

      <footer className="border-t-2 border-blue-200 bg-white py-8">
        <div className="mx-auto max-w-6xl px-4 text-center text-sm text-gray-600 sm:px-6 lg:px-8">
          <p className="mb-2">{t("landing.footer.project")}</p>
          <p>
            {t("landing.footer.prod")}{" "}
            <a href="https://datamodel.hisqu.de" className="font-semibold text-blue-600 hover:text-blue-700">
              datamodel.hisqu.de
            </a>
          </p>
        </div>
      </footer>
    </div>
  );
};

export default LandingPage;
