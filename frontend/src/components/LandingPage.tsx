import React from "react";
import { useNavigate } from "react-router-dom";
import { useAuth } from "../auth/AuthContext";

const LandingPage: React.FC = () => {
  const navigate = useNavigate();
  const { isAuthenticated } = useAuth();

  React.useEffect(() => {
    if (isAuthenticated) {
      navigate("/app");
    }
  }, [isAuthenticated, navigate]);

  return (
    <div className="min-h-screen bg-gradient-to-br from-blue-50 via-white to-blue-50">
      {/* Header */}
      <header className="border-b border-blue-200 bg-white/80 backdrop-blur-sm sticky top-0 z-50">
        <div className="max-w-6xl mx-auto px-4 sm:px-6 lg:px-8 py-4 flex items-center justify-between">
          <div>
            <h1 className="text-2xl font-bold text-gray-900">Datamodel Workflow</h1>
            <p className="text-sm text-gray-600">Plattform zur historischen Regest-Verarbeitung</p>
          </div>
          <button
            onClick={() => navigate("/login")}
            className="rounded-md bg-blue-600 hover:bg-blue-700 px-4 py-2 text-sm text-white font-semibold transition-colors"
          >
            Anmelden
          </button>
        </div>
      </header>

      {/* Hero Section */}
      <section className="max-w-6xl mx-auto px-4 sm:px-6 lg:px-8 py-20">
        <div className="grid md:grid-cols-2 gap-12 items-center">
          <div>
            <h2 className="text-5xl md:text-6xl font-bold mb-6 leading-tight text-gray-900">
              Historische Dokumente strukturiert erfassen
            </h2>
            <p className="text-xl text-gray-700 mb-4 leading-relaxed">
              Arbeiten Sie mit mittelalterlichen Regesten in einer strukturierten, kollaborativen Umgebung.
            </p>
            <p className="text-lg text-gray-600 mb-8 leading-relaxed">
              Annotieren Sie Entitäten, bauen Sie Wissensmodelle auf und stellen Sie aussagekräftige Fragen zu Ihren historischen Quellen.
            </p>
            <div className="flex gap-4">
              <button
                onClick={() => navigate("/login")}
                className="rounded-lg bg-blue-600 hover:bg-blue-700 px-8 py-3 font-semibold text-white transition-colors"
              >
                Jetzt starten
              </button>
              <button
                onClick={() => document.getElementById("workflow")?.scrollIntoView({ behavior: "smooth" })}
                className="rounded-lg border-2 border-blue-600 text-blue-600 hover:bg-blue-50 px-8 py-3 font-semibold transition-colors"
              >
                Mehr erfahren
              </button>
            </div>
          </div>
          <div className="hidden md:block">
            <div className="bg-gradient-to-br from-blue-100 to-blue-50 rounded-lg p-8 border-2 border-blue-200">
              <div className="space-y-4 text-center">
                <div className="text-5xl mb-4">📜</div>
                <p className="text-gray-700 font-semibold">Mittelalterliche Urkunde</p>
                <div className="my-4 text-2xl">↓</div>
                <div className="bg-white rounded p-3 border border-blue-200 text-sm text-gray-700">
                  <p className="font-semibold mb-2">Annotierte Entitäten</p>
                  <p className="text-xs">Orte, Personen, Daten...</p>
                </div>
                <div className="my-4 text-2xl">↓</div>
                <div className="bg-white rounded p-3 border border-blue-200 text-sm text-gray-700">
                  <p className="font-semibold mb-2">Wissensmodell</p>
                  <p className="text-xs">Beziehungen & Struktur</p>
                </div>
              </div>
            </div>
          </div>
        </div>
      </section>

      {/* Workflow Section */}
      <section id="workflow" className="bg-white border-t-2 border-b-2 border-blue-200 py-16">
        <div className="max-w-6xl mx-auto px-4 sm:px-6 lg:px-8">
          <h3 className="text-4xl font-bold mb-12 text-center text-gray-900">Der Regest-Arbeitsablauf</h3>
          <div className="grid md:grid-cols-3 gap-8">
            {[
              {
                number: "1",
                title: "Rohregeste",
                description: "Beginnen Sie mit dem Text der ursprünglichen Urkundenabstraktion. Durchsuchen und navigieren Sie die komplette Sammlung von mittelalterlichen Regesten.",
                icon: "📄"
              },
              {
                number: "2",
                title: "Entitäten annotieren",
                description: "Identifizieren und kennzeichnen Sie wichtige Entitäten: Personen, Orte, Daten und Ereignisse. Bauen Sie ein strukturiertes Verständnis jedes Dokuments auf.",
                icon: "🏷️"
              },
              {
                number: "3",
                title: "Wissensmodelle erstellen",
                description: "Definieren Sie Beziehungen und erstellen Sie Ontologien. Stellen Sie Kompetenzfragen, um Ihre Modelle gegen das Quellenmaterial zu validieren.",
                icon: "🧠"
              }
            ].map((step, idx) => (
              <div key={idx} className="bg-blue-50 rounded-lg p-6 border-2 border-blue-200">
                <div className="flex items-start gap-4 mb-4">
                  <div className="text-4xl">{step.icon}</div>
                  <div className="bg-blue-600 text-white rounded-full w-10 h-10 flex items-center justify-center font-bold text-lg flex-shrink-0">
                    {step.number}
                  </div>
                </div>
                <h4 className="text-lg font-semibold text-gray-900 mb-2">{step.title}</h4>
                <p className="text-gray-700 text-sm">{step.description}</p>
              </div>
            ))}
          </div>
        </div>
      </section>

      {/* Features Section */}
      <section className="max-w-6xl mx-auto px-4 sm:px-6 lg:px-8 py-16">
        <h3 className="text-4xl font-bold mb-12 text-center text-gray-900">Das können Sie tun</h3>
        <div className="grid md:grid-cols-2 gap-8">
          {[
            {
              title: "Ihre Dokumente durchsuchen",
              description: "Navigieren Sie durch Regeste, gefiltert nach Verarbeitungsstufe (Rohtext, annotiert, modelliert) oder suchen sie per Regestnummer direkt nach dem gewünschten Eintrag.",
              icon: "🔍"
            },
            {
              title: "Präzise annotieren",
              description: "Kennzeichnen Sie Entitäten konsistent unter Verwendung gemeinsamer Annotationsrichtlinien. Verfolgen Sie mehrere Versionen, während sich Ihr Verständnis entwickelt.",
              icon: "✏️"
            },
            {
              title: "Wissen modellieren",
              description: "Erstellen Sie formale Ontologien, die die Struktur und Beziehungen in Ihren Dokumenten beschreiben. Repräsentieren Sie, was Sie wissen.",
              icon: "🗂️"
            },
            {
              title: "Zusammenarbeiten",
              description: "Arbeiten Sie mit anderen Forschern. Gemeinsame Annotationsrichtlinien und Versionskontrolle gewährleisten Konsistenz im Team.",
              icon: "👥"
            },
            
          ].map((feature, idx) => (
            <div key={idx} className="bg-white rounded-lg p-6 border-2 border-blue-100 hover:border-blue-300 transition-colors">
              <div className="flex items-start gap-4">
                <div className="text-3xl flex-shrink-0">{feature.icon}</div>
                <div>
                  <h4 className="text-lg font-semibold text-gray-900 mb-2">{feature.title}</h4>
                  <p className="text-gray-700 text-sm">{feature.description}</p>
                </div>
              </div>
            </div>
          ))}
        </div>
      </section>

      {/* CTA Section */}
      <section className="bg-blue-600 text-white py-16">
        <div className="max-w-6xl mx-auto px-4 sm:px-6 lg:px-8 text-center">
          <h3 className="text-4xl font-bold mb-4">Bereit, Ihre Regeste zu verarbeiten?</h3>
          <p className="text-lg text-blue-50 mb-8">Treten Sie Kollegen bei der Analyse mittelalterlicher Regeste mit strukturierter Annotation und Wissenmodellierung bei.</p>
          <button
            onClick={() => navigate("/login")}
            className="rounded-lg bg-white text-blue-600 hover:bg-blue-50 px-8 py-3 font-bold transition-colors text-lg"
          >
            Anmelden oder Konto erstellen
          </button>
        </div>
      </section>

      {/* Footer */}
      <footer className="border-t-2 border-blue-200 bg-white py-8">
        <div className="max-w-6xl mx-auto px-4 sm:px-6 lg:px-8 text-center text-gray-600 text-sm">
          <p className="mb-2">Teil des HisQu-Projekts für Digital Humanities</p>
          <p>
            Produktionsversion:{" "}
            <a href="https://datamodel.hisqu.de" className="text-blue-600 hover:text-blue-700 font-semibold">
              datamodel.hisqu.de
            </a>
          </p>
        </div>
      </footer>
    </div>
  );
};

export default LandingPage;