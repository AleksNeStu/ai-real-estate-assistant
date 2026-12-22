"""
Tests for the model a tool speaks with.

A tool uses the model the application resolved. When the application decided
against a model - no key, or the limit is reached - the tool must not build one
of its own on the deployment's account.
"""

from unittest.mock import patch

from core.test_double import TestDoubleLLM
from tools.listing_generator_tools import (
    HeadlineGeneratorTool,
    PropertyDescriptionGeneratorTool,
    SocialMediaContentGeneratorTool,
)
from tools.llm_resolution import NO_MODEL, resolve_tool_llm
from tools.neighborhood_summary import NeighborhoodSummaryTool
from tools.price_forecast_tools import PriceForecastTool

AI_TOOLS = (
    PropertyDescriptionGeneratorTool,
    HeadlineGeneratorTool,
    SocialMediaContentGeneratorTool,
    PriceForecastTool,
    NeighborhoodSummaryTool,
)


class TestResolveToolLLM:
    def test_the_injected_model_is_used_as_it_is(self):
        model = object()

        assert resolve_tool_llm(model) is model

    def test_no_model_means_no_model(self):
        with patch("models.provider_factory.ModelProviderFactory.create_model") as create_model:
            assert resolve_tool_llm(NO_MODEL) is None

        create_model.assert_not_called()

    def test_the_test_double_answers_when_the_tests_ask_for_it(self):
        with patch("config.settings.settings.llm_test_double", True):
            model = resolve_tool_llm()

        assert isinstance(model, TestDoubleLLM)

    def test_with_the_double_no_provider_is_asked(self):
        with patch("config.settings.settings.llm_test_double", True):
            with patch("models.provider_factory.ModelProviderFactory.create_model") as create_model:
                resolve_tool_llm()

        create_model.assert_not_called()


class TestTheToolsSpeakWithTheApplicationModel:
    def test_every_tool_keeps_the_injected_model(self):
        model = object()

        for tool_class in AI_TOOLS:
            tool = tool_class(llm=model)
            assert tool._llm is model, tool_class.__name__

    def test_every_tool_speaks_with_the_double(self):
        with patch("config.settings.settings.llm_test_double", True):
            for tool_class in AI_TOOLS:
                tool = tool_class()
                assert isinstance(tool._llm, TestDoubleLLM), tool_class.__name__

    def test_no_tool_asks_a_provider_with_the_double(self):
        with patch("config.settings.settings.llm_test_double", True):
            with patch("models.provider_factory.ModelProviderFactory.create_model") as create_model:
                for tool_class in AI_TOOLS:
                    tool_class()

        create_model.assert_not_called()
