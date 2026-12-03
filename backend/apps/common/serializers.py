"""Shared serializers for consistent error responses and schema documentation."""

from rest_framework import serializers


class ErrorDetailSerializer(serializers.Serializer):
    code = serializers.CharField()
    message = serializers.CharField()
    details = serializers.DictField(default=dict)


class ErrorEnvelopeSerializer(serializers.Serializer):
    """Consistent error envelope returned by all failed API responses."""

    error = ErrorDetailSerializer()
