"""The one configuration of the DMW server (NFR-13, NFR-14, architecture §7).

`DmwSettings` has one section per module plus `server`, `mongo` and `logging`. No setting
has a default in code: every default lives in `configuration_defaults.toml` in `dmw/kernel/`.
Values are layered, later layers winning:

1. `configuration_defaults.toml` (checked in, shipped with the package);
2. an optional local TOML file with the same layout, named by the environment variable
   `DMW_LOCAL_CONFIGURATION_FILE`;
3. environment variables `DMW_<SECTION>__<SETTING>`, for example `DMW_MONGO__DATABASE_NAME`.

Any invalid, unknown or missing value stops startup with `ErrorCode.CONFIGURATION_INVALID`,
naming each offending setting. So does a `DMW_` environment variable that names no setting
and is not one of `NON_SETTING_ENVIRONMENT_VARIABLES`. Values themselves are never echoed,
since some are secret.
"""

from __future__ import annotations

from dmw.kernel.config.accounts import (
    AccountsSettings,
    CompanionAppSettings,
    CompanionIdentitySettings,
    CookieSameSite,
    EmailSenderKind,
    EmailSettings,
    LoginThrottlingSettings,
    MemberPermissionSettings,
    PasswordHashingSettings,
    RequestThrottlingSettings,
    SelfRegistration,
    SessionCookieSettings,
    SignUpApproval,
    SignUpSettings,
)
from dmw.kernel.config.content import (
    CandidateFieldAction,
    CandidateSettings,
    CapabilityKeySetting,
    CapabilitySetting,
    ConflictLevelName,
    ConflictRuleSettings,
    ContentSettings,
    HostingSettings,
    ReviewSettings,
    SecondReviewerPolicy,
)
from dmw.kernel.config.data import (
    CheckSettings,
    CompanionAppDataSettings,
    ComposeRuntimeSettings,
    DataSettings,
    DirectoryTargetSettings,
    ExportSettings,
    ExportTargetSettings,
    GraphStoreTargetSettings,
    IdentifierSettings,
    KnowledgeSettings,
    ResearchSpaceSettings,
    ShaclEngineName,
    SuppliedShapesSettings,
)
from dmw.kernel.config.loader import (
    DEFAULTS_FILE_NAME,
    ENVIRONMENT_VARIABLE_NESTED_DELIMITER,
    ENVIRONMENT_VARIABLE_PREFIX,
    LOCAL_CONFIGURATION_FILE_ENVIRONMENT_VARIABLE,
    NON_SETTING_ENVIRONMENT_VARIABLES,
    TEST_MONGO_URL_ENVIRONMENT_VARIABLE,
    ConfigurationValues,
    DmwSettings,
    known_environment_variable_names,
    load_settings,
    merge_configuration_values,
    shipped_capability_vocabulary,
)
from dmw.kernel.config.section import (
    SettingsSection,
)
from dmw.kernel.config.server import (
    LoggingSettings,
    LogLevel,
    MongoSettings,
    ServerSettings,
)
from dmw.kernel.config.threads import (
    FRAME_HEADROOM_BYTES,
    AgentMemoryPolicyName,
    AnsweringPolicyName,
    BatchRunSettings,
    ConnectorHubSettings,
    LiveUpdatesSettings,
    McpEndpointSettings,
    MemorySettings,
    PreparationSettings,
    SecretPatternSetting,
    ServerKeysSettings,
    ThreadsSettings,
    ToolRunSettings,
    TrialGrantSettings,
)

__all__ = [
    "DEFAULTS_FILE_NAME",
    "ENVIRONMENT_VARIABLE_NESTED_DELIMITER",
    "ENVIRONMENT_VARIABLE_PREFIX",
    "FRAME_HEADROOM_BYTES",
    "LOCAL_CONFIGURATION_FILE_ENVIRONMENT_VARIABLE",
    "NON_SETTING_ENVIRONMENT_VARIABLES",
    "TEST_MONGO_URL_ENVIRONMENT_VARIABLE",
    "AccountsSettings",
    "AgentMemoryPolicyName",
    "AnsweringPolicyName",
    "BatchRunSettings",
    "CandidateFieldAction",
    "CandidateSettings",
    "CapabilityKeySetting",
    "CapabilitySetting",
    "CheckSettings",
    "CompanionAppDataSettings",
    "CompanionAppSettings",
    "CompanionIdentitySettings",
    "ComposeRuntimeSettings",
    "ConfigurationValues",
    "ConflictLevelName",
    "ConflictRuleSettings",
    "ConnectorHubSettings",
    "ContentSettings",
    "CookieSameSite",
    "DataSettings",
    "DirectoryTargetSettings",
    "DmwSettings",
    "EmailSenderKind",
    "EmailSettings",
    "ExportSettings",
    "ExportTargetSettings",
    "GraphStoreTargetSettings",
    "HostingSettings",
    "IdentifierSettings",
    "KnowledgeSettings",
    "LiveUpdatesSettings",
    "LogLevel",
    "LoggingSettings",
    "LoginThrottlingSettings",
    "McpEndpointSettings",
    "MemberPermissionSettings",
    "MemorySettings",
    "MongoSettings",
    "PasswordHashingSettings",
    "PreparationSettings",
    "RequestThrottlingSettings",
    "ResearchSpaceSettings",
    "ReviewSettings",
    "SecondReviewerPolicy",
    "SecretPatternSetting",
    "SelfRegistration",
    "ServerKeysSettings",
    "ServerSettings",
    "SessionCookieSettings",
    "SettingsSection",
    "ShaclEngineName",
    "SignUpApproval",
    "SignUpSettings",
    "SuppliedShapesSettings",
    "ThreadsSettings",
    "ToolRunSettings",
    "TrialGrantSettings",
    "known_environment_variable_names",
    "load_settings",
    "merge_configuration_values",
    "shipped_capability_vocabulary",
]
